"""Independent constraint checker. Does not import the scheduler or expert solver.

The snapshot's travel matrix is authoritative *estimated input data*. Recompute
costs/chronology from it; do not trust model/tool-reported totals or an expert route.
"""
from source_code.environment.schema import minutes


class ItineraryValidator:
    def __init__(self, store):
        self.store = store
        self._leg_minima = {}

    def prove_impossible(self, task):
        pois = [p for p in self.store.all(task.city) if p["id"] not in task.excluded_ids]
        eligible = [p for p in pois if all(p.get(k) is not None for k in ("price_cents", "stay_minutes", "open_minute", "close_minute"))]
        # Missing records cannot be used as evidence that a real task is impossible.
        if len(eligible) != len(pois) or not eligible:
            return None
        count = task.min_stops
        if len(eligible) < count:
            return {"reason": "candidate_count", "available": len(eligible), "required": count}
        if task.city not in self._leg_minima:
            all_ids = [p["id"] for p in self.store.all(task.city)]
            values = [self.store.leg(a, b) for a in all_ids for b in all_ids if a != b]
            if not values or any(v is None for v in values):
                self._leg_minima[task.city] = (0, 0)
            else:
                self._leg_minima[task.city] = (min(v["cost_cents"] for v in values), min(v["duration_minutes"] for v in values))
        min_fare, min_duration = self._leg_minima[task.city]
        cost_lower = sum(sorted(p["price_cents"] for p in eligible)[:count]) + (count - 1) * min_fare
        time_lower = sum(sorted(p["stay_minutes"] for p in eligible)[:count]) + (count - 1) * min_duration
        available = minutes(task.end_time) - minutes(task.start_time)
        if cost_lower > task.budget_cents:
            return {"reason": "budget", "minimum_cents_lower_bound": cost_lower, "budget_cents": task.budget_cents,
                    "basis": "cheapest minimum-count tickets plus globally minimum inter-attraction fares"}
        if time_lower > available:
            return {"reason": "time", "minimum_minutes_lower_bound": time_lower, "available_minutes": available,
                    "basis": "shortest minimum-count stays plus globally minimum leg durations; waiting omitted"}
        return None

    def validate(self, task, plan):
        errors = []

        def fail(code, detail=""):
            errors.append({"code": code, "detail": detail})

        ids = plan.get("ids", [])
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            return {"valid": False, "errors": [{"code": "INVALID_PLAN", "detail": "ids must be a list of strings"}]}
        if len(ids) != len(set(ids)):
            fail("DUPLICATE_ID")
        if not task.min_stops <= len(ids) <= task.max_stops:
            fail("VISIT_COUNT")
        if not set(task.required_ids) <= set(ids):
            fail("MISSING_REQUIRED")
        if set(task.excluded_ids) & set(ids):
            fail("EXCLUDED_ID")
        if plan.get("city") != task.city:
            fail("CITY_MISMATCH")
        pois = [self.store.poi(i) for i in ids]
        for identifier, poi in zip(ids, pois):
            if poi is None:
                fail("UNKNOWN_ID", identifier)
            elif poi["city"] != task.city:
                fail("CITY_MISMATCH", identifier)
            elif any(poi.get(k) is None for k in ("price_cents", "stay_minutes", "open_minute", "close_minute")):
                fail("INCOMPLETE_DATA", identifier)
        visits = plan.get("visits", [])
        reported_legs = plan.get("legs", [])
        if not isinstance(visits, list) or len(visits) != len(ids) or not isinstance(reported_legs, list) or len(reported_legs) != max(0, len(ids) - 1):
            fail("INVALID_PLAN", "Wrong visit/leg count")
        if errors and (any(p is None for p in pois) or any(e["code"] in {"INCOMPLETE_DATA", "INVALID_PLAN"} for e in errors)):
            return {"valid": False, "errors": errors}
        tickets = sum(p["price_cents"] for p in pois)
        transport = 0
        previous_end = minutes(task.start_time)
        try:
            for index, (identifier, poi, visit) in enumerate(zip(ids, pois, visits)):
                if visit.get("id") != identifier:
                    fail("VISIT_ID_MISMATCH", identifier)
                earliest = previous_end
                if index:
                    leg = self.store.leg(ids[index - 1], identifier)
                    if leg is None:
                        fail("MISSING_TRANSPORT", identifier)
                        continue
                    transport += leg["cost_cents"]
                    earliest += leg["duration_minutes"]
                    reported = reported_legs[index - 1]
                    expected = {"from": ids[index - 1], "to": identifier, "minutes": leg["duration_minutes"], "cost": leg["cost_cents"]}
                    if reported != expected:
                        fail("TRANSPORT_MISMATCH", identifier)
                start, end = minutes(visit["start"]), minutes(visit["end"])
                if start < earliest or end - start < poi["stay_minutes"]:
                    fail("TIME_INFEASIBLE", identifier)
                if start < poi["open_minute"] or end > poi["close_minute"]:
                    fail("OPEN_HOURS", identifier)
                if start < minutes(task.start_time) or end > minutes(task.end_time):
                    fail("TIME_EXCEEDED", identifier)
                if type(visit.get("ticket")) is not int or visit["ticket"] != poi["price_cents"]:
                    fail("TICKET_MISMATCH", identifier)
                previous_end = end
            if minutes(plan["finish"]) != previous_end:
                fail("FINISH_MISMATCH")
        except (ValueError, TypeError, KeyError, AttributeError):
            fail("INVALID_PLAN", "Malformed time/visit/leg fields")
        cost = {"tickets": tickets, "transport": transport, "total": tickets + transport}
        reported_cost = plan.get("cost")
        if not isinstance(reported_cost, dict) or reported_cost != cost or any(type(v) is not int for v in reported_cost.values()):
            fail("COST_MISMATCH")
        if cost["total"] > task.budget_cents:
            fail("BUDGET_EXCEEDED")
        covered = sorted(set(task.preferences) & {p["category"] for p in pois})
        return {"valid": not errors, "errors": errors, "computed_cost": cost,
                "preferences_covered": covered, "preferences_requested": list(task.preferences),
                "budget_satisfied": cost["total"] <= task.budget_cents,
                "time_satisfied": not any(e["code"] in {"TIME_INFEASIBLE", "TIME_EXCEEDED", "OPEN_HOURS", "FINISH_MISMATCH", "INVALID_PLAN", "MISSING_TRANSPORT"} for e in errors)}
