"""The three shared tools and a bounded session executor. Never invokes a solver."""
from copy import deepcopy
import time

from pydantic import ValidationError

from source_code.common import canonical, compact
from source_code.environment.planning import PlanDataError, schedule_selected
from source_code.environment.schema import ARGUMENT_MODELS, CreateArgs, GetArgs, SearchArgs, TaskSpec
from source_code.environment.validator import ItineraryValidator
from source_code.inference.tool_protocol import InvalidToolCall, parse_tool_calls


def error(code, **details):
    return {"ok": False, "error": {"code": code, **details}}


class ToolExecutor:
    def __init__(self, store, task: TaskSpec, max_calls=5, timeout_seconds=1.0, clock=time.monotonic):
        if type(max_calls) is not int or not 1 <= max_calls <= 5 or timeout_seconds <= 0:
            raise ValueError("A session allows one to five calls and a positive timeout")
        self.store, self.task = store, task
        self.validator = ItineraryValidator(store)
        self.max_calls, self.timeout_seconds, self.clock = max_calls, timeout_seconds, clock
        self._events, self._seen = [], set()
        self._terminated = False

    @property
    def events(self):
        return deepcopy(self._events)

    def execute_text(self, text):
        if self._terminated:
            return error("SESSION_CLOSED")
        if len(self._events) >= self.max_calls:
            return error("CALL_LIMIT")
        try:
            calls = parse_tool_calls(text, set(ARGUMENT_MODELS), max_calls=1)
            if len(calls) != 1:
                raise InvalidToolCall("One call is required per step")
        except (InvalidToolCall, RecursionError):
            return self._record("invalid", {}, error("INVALID_TOOL_JSON"))
        return self.execute(calls[0]["name"], calls[0]["arguments"])

    def _record(self, name, arguments, result):
        self._events.append({"step": len(self._events) + 1, "name": name, "arguments": deepcopy(arguments), "result": deepcopy(result)})
        return result

    def execute(self, name, arguments):
        if self._terminated:
            return error("SESSION_CLOSED")
        if len(self._events) >= self.max_calls:
            return error("CALL_LIMIT")
        start = self.clock()
        if not isinstance(name, str) or name not in ARGUMENT_MODELS:
            return self._record(str(name), {}, error("UNKNOWN_TOOL"))
        try:
            if not isinstance(arguments, dict) or len(compact(arguments)) > 8_000:
                return self._record(name, {}, error("INVALID_ARGUMENTS"))
            args = ARGUMENT_MODELS[name].model_validate(arguments)
        except ValidationError as exc:
            return self._record(name, {}, error("INVALID_ARGUMENTS", details=[{"field": list(e["loc"]), "message": e["msg"][:160]} for e in exc.errors()[:3]]))
        except (ValueError, TypeError, RecursionError):
            return self._record(name, {}, error("INVALID_ARGUMENTS"))
        normalized = args.model_dump(mode="json")
        signature = canonical([name, normalized])
        if signature in self._seen:
            return self._record(name, normalized, error("REPEATED_CALL"))
        self._seen.add(signature)
        if isinstance(args, SearchArgs):
            result = self._search(args)
        elif isinstance(args, GetArgs):
            result = self._get(args)
        else:
            result = self._create(args)
        if self.clock() - start > self.timeout_seconds:
            self._terminated = True
            result = error("TIMEOUT")
        if len(compact(result)) > 12_000:
            result = error("RESULT_TOO_LONG")
        return self._record(name, normalized, result)

    def _search(self, args):
        if args.city != self.task.city or args.city not in {p["city"] for p in self.store.all()}:
            return error("UNSUPPORTED_CITY")
        # Discovery may inspect an unaffordable mandatory POI to explain failure.
        # The immutable session budget is enforced by create_itinerary, never by a model-supplied override.
        ceiling = args.max_price if args.max_price is not None else 1_000_000
        rows = [p for p in self.store.all(args.city) if p["id"] not in self.task.excluded_ids
                and p["price_cents"] is not None and p["price_cents"] <= ceiling
                and (not args.query or args.query.casefold() in p["name"].casefold())
                and (not args.categories or p["category"] in args.categories)]
        if args.query:
            rows.sort(key=lambda p: (p["name"].casefold() != args.query.casefold(), p["id"]))
        return {"ok": True, "attractions": [{"id": p["id"], "name": p["name"], "category": p["category"], "price": p["price_cents"]} for p in rows[:args.limit]]}

    def _get(self, args):
        rows = []
        for identifier in args.ids:
            poi = self.store.poi(identifier)
            if poi is None:
                return error("UNKNOWN_ID", id=identifier)
            if poi["city"] != self.task.city:
                return error("CITY_MISMATCH", id=identifier)
            # Omit repetitive provenance from model context; preserve it in the SQLite source fields.
            rows.append({"id": identifier, "name": poi["name"], "price": poi["price_cents"],
                         "open": None if poi["open_minute"] is None else f"{poi['open_minute']//60:02d}:{poi['open_minute']%60:02d}",
                         "close": None if poi["close_minute"] is None else f"{poi['close_minute']//60:02d}:{poi['close_minute']%60:02d}",
                         "stay": poi["stay_minutes"], "lat": poi["lat"], "lon": poi["lon"]})
        return {"ok": True, "attractions": rows}

    def _create(self, args: CreateArgs):
        if (args.budget, args.start_time, args.end_time) != (self.task.budget_cents, self.task.start_time, self.task.end_time):
            return error("CONSTRAINT_MISMATCH", expected={"budget": self.task.budget_cents, "start_time": self.task.start_time, "end_time": self.task.end_time})
        try:
            plan = schedule_selected(self.store, self.task, args.attraction_ids)
        except PlanDataError as exc:
            result = error(exc.code, detail=str(exc))
            if exc.code == "TIME_EXCEEDED":
                proof = self.validator.prove_impossible(self.task)
                if proof:
                    result["error"]["global_infeasibility"] = proof
            return result
        validation = self.validator.validate(self.task, plan)
        if not validation["valid"]:
            result = error("CONSTRAINT_VIOLATION", violations=validation["errors"])
            proof = self.validator.prove_impossible(self.task)
            if proof:
                result["error"]["global_infeasibility"] = proof
            return result
        return {"ok": True, "itinerary": plan, "preferences_covered": validation["preferences_covered"]}
