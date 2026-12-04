"""Independent golden cases for arithmetic, boundaries, protocol and attribution."""
from decimal import InvalidOperation
import tempfile
from pathlib import Path
import unittest

from pydantic import ValidationError

from source_code.common import ROOT, file_sha
from source_code.data_pipeline.build_snapshot import build_snapshot, hours_to_minutes, yuan_to_cents
from source_code.environment.planning import PlanDataError, schedule_selected
from source_code.environment.schema import TaskSpec
from source_code.environment.solver import solve_candidates
from source_code.environment.store import SnapshotStore
from source_code.environment.tools import ToolExecutor
from source_code.environment.validator import ItineraryValidator


def fixture_store(**updates):
    pois = [{"id": f"BJ{i:04d}", "city": "北京", "name": f"模拟景点{i}", "category": "culture",
             "lat": 39.9, "lon": 116.4 + i / 100, "price_cents": price,
             "open_minute": 540, "close_minute": 1020, "stay_minutes": 30} for i, price in [(1, 1000), (2, 2000), (3, 0)]]
    for poi in pois:
        poi.update(updates.get(poi["id"], {}))
    legs = [{"origin_id": a["id"], "destination_id": b["id"], "duration_minutes": 10, "cost_cents": 500} for a in pois for b in pois if a != b]
    return SnapshotStore(pois, legs, {"config": {"source_release": "explicitly_simulated_unit_fixture"}})


def fixture_task(**updates):
    values = {"city": "北京", "budget_cents": 3500, "start_time": "09:00", "end_time": "10:10", "min_stops": 2, "max_stops": 2}
    values.update(updates)
    return TaskSpec(**values)


def golden_plan():
    # Deliberately handwritten independently of schedule_selected.
    return {"city": "北京", "ids": ["BJ0001", "BJ0002"],
            "visits": [{"id": "BJ0001", "start": "09:00", "end": "09:30", "ticket": 1000},
                       {"id": "BJ0002", "start": "09:40", "end": "10:10", "ticket": 2000}],
            "legs": [{"from": "BJ0001", "to": "BJ0002", "minutes": 10, "cost": 500}],
            "cost": {"tickets": 3000, "transport": 500, "total": 3500}, "finish": "10:10"}


class ConstraintTests(unittest.TestCase):
    def setUp(self):
        self.store = fixture_store()
        self.validator = ItineraryValidator(self.store)

    def codes(self, task, plan):
        return {e["code"] for e in self.validator.validate(task, plan)["errors"]}

    def test_exact_money_and_time_boundary(self):
        self.assertTrue(self.validator.validate(fixture_task(), golden_plan())["valid"])

    def test_one_cent_over_budget(self):
        self.assertIn("BUDGET_EXCEEDED", self.codes(fixture_task(budget_cents=3499), golden_plan()))

    def test_one_minute_over_time(self):
        self.assertIn("TIME_EXCEEDED", self.codes(fixture_task(end_time="10:09"), golden_plan()))

    def test_scheduler_matches_hand_calculation(self):
        result = schedule_selected(self.store, fixture_task(), ["BJ0001", "BJ0002"])
        self.assertEqual(result["cost"], golden_plan()["cost"])
        self.assertEqual(result["visits"], golden_plan()["visits"])

    def test_opening_wait_is_real(self):
        store = fixture_store(BJ0002={"open_minute": 600})
        task = fixture_task(end_time="11:00")
        plan = schedule_selected(store, task, ["BJ0001", "BJ0002"])
        self.assertEqual(plan["visits"][1]["start"], "10:00")
        self.assertEqual(plan["finish"], "10:30")
        self.assertTrue(ItineraryValidator(store).validate(task, plan)["valid"])

    def test_not_enough_stay_before_closing(self):
        validator = ItineraryValidator(fixture_store(BJ0002={"close_minute": 609}))
        self.assertIn("OPEN_HOURS", {e["code"] for e in validator.validate(fixture_task(), golden_plan())["errors"]})

    def test_overlapping_or_shortened_visits(self):
        plan = golden_plan()
        plan["visits"][1]["start"] = "09:39"
        self.assertIn("TIME_INFEASIBLE", self.codes(fixture_task(), plan))
        plan = golden_plan()
        plan["visits"][1]["end"] = "10:09"
        self.assertIn("TIME_INFEASIBLE", self.codes(fixture_task(), plan))

    def test_required_and_excluded(self):
        self.assertIn("MISSING_REQUIRED", self.codes(fixture_task(required_ids=("BJ0003",)), golden_plan()))
        self.assertIn("EXCLUDED_ID", self.codes(fixture_task(excluded_ids=("BJ0001",)), golden_plan()))

    def test_unknown_duplicate_and_cross_city(self):
        plan = golden_plan()
        plan["ids"][1] = "BJ9999"
        self.assertIn("UNKNOWN_ID", self.codes(fixture_task(), plan))
        plan = golden_plan()
        plan["ids"][1] = "BJ0001"
        self.assertIn("DUPLICATE_ID", self.codes(fixture_task(), plan))
        self.assertIn("CITY_MISMATCH", self.codes(fixture_task(city="上海"), golden_plan()))

    def test_alternate_routes_accepted(self):
        task = fixture_task(end_time="11:00")
        for route in [["BJ0001", "BJ0002"], ["BJ0002", "BJ0001"], ["BJ0003", "BJ0001"]]:
            self.assertTrue(self.validator.validate(task, schedule_selected(self.store, task, route))["valid"])

    def test_reported_totals_and_legs_are_not_trusted(self):
        for mutate in [lambda p: p["cost"].update(total=1), lambda p: p["legs"][0].update(minutes=0), lambda p: p["visits"][0].update(ticket=0)]:
            plan = golden_plan()
            mutate(plan)
            self.assertFalse(self.validator.validate(fixture_task(), plan)["valid"])

    def test_malformed_plan_has_structured_failure(self):
        plan = golden_plan()
        plan["cost"] = "invented"
        self.assertFalse(self.validator.validate(fixture_task(), plan)["valid"])

    def test_global_proof_is_a_lower_bound_not_candidate_exhaustion(self):
        low = fixture_task(budget_cents=0)
        proof = self.validator.prove_impossible(low)
        self.assertEqual(proof["reason"], "budget")
        short = fixture_task(budget_cents=10000, end_time="09:01")
        self.assertEqual(self.validator.prove_impossible(short)["reason"], "time")
        normal = fixture_task()
        self.assertIsNone(self.validator.prove_impossible(normal))
        limited = solve_candidates(self.store, normal, ["BJ0001"])
        self.assertIsNone(limited["ids"])
        self.assertFalse(limited["globally_infeasible"])

    def test_solver_result_checked_independently(self):
        task = fixture_task(required_ids=("BJ0002",))
        result = solve_candidates(self.store, task, ["BJ0001", "BJ0002", "BJ0003"])
        self.assertIsNotNone(result["ids"])
        self.assertTrue(self.validator.validate(task, schedule_selected(self.store, task, result["ids"]))["valid"])

    def test_no_false_global_infeasibility_on_exhaustive_small_world(self):
        for budget in [0, 499, 500, 1499, 1500, 3499, 3500]:
            for end in ["09:01", "09:30", "10:10", "11:00"]:
                task = fixture_task(budget_cents=budget, end_time=end)
                exact = solve_candidates(self.store, task, ["BJ0001", "BJ0002", "BJ0003"])
                if exact["ids"] is not None:
                    self.assertIsNone(self.validator.prove_impossible(task))

    def test_missing_is_not_zero(self):
        store = fixture_store(BJ0001={"price_cents": None})
        with self.assertRaises(PlanDataError):
            schedule_selected(store, fixture_task(), ["BJ0001", "BJ0002"])
        self.assertIsNone(ItineraryValidator(store).prove_impossible(fixture_task(budget_cents=0)))
        zero = fixture_task(budget_cents=1500)
        plan = schedule_selected(self.store, zero, ["BJ0001", "BJ0003"])
        self.assertTrue(self.validator.validate(zero, plan)["valid"])


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.store, self.task = fixture_store(), fixture_task()
        self.executor = ToolExecutor(self.store, self.task)

    def create(self, **updates):
        args = {"attraction_ids": ["BJ0001", "BJ0002"], "start_time": "09:00", "end_time": "10:10", "budget": 3500}
        args.update(updates)
        return self.executor.execute("create_itinerary", args)

    def test_original_request_cannot_be_relaxed(self):
        self.assertEqual(self.create(budget=999999)["error"]["code"], "CONSTRAINT_MISMATCH")
        self.assertEqual(self.create(end_time="23:59")["error"]["code"], "CONSTRAINT_MISMATCH")
        self.assertEqual(self.task.budget_cents, 3500)

    def test_selection_not_replaced_on_failure(self):
        result = self.create(attraction_ids=["BJ0001", "BJ9999"])
        self.assertFalse(result["ok"])
        self.assertNotIn("itinerary", result)
        self.assertEqual(self.executor.events[-1]["arguments"]["attraction_ids"], ["BJ0001", "BJ9999"])

    def test_unknown_and_duplicate_ids(self):
        self.assertEqual(self.create(attraction_ids=["BJ0001", "BJ9999"])["error"]["code"], "UNKNOWN_ID")
        self.assertEqual(self.create(attraction_ids=["BJ0001", "BJ0001"])["error"]["code"], "INVALID_ARGUMENTS")

    def test_money_type_is_strict(self):
        self.assertEqual(self.create(budget=3500.0)["error"]["code"], "INVALID_ARGUMENTS")
        self.assertEqual(self.create(budget=True)["error"]["code"], "INVALID_ARGUMENTS")

    def test_repeated_calls_and_maximum_call_budget(self):
        args = {"city": "北京"}
        self.assertTrue(self.executor.execute("search_attractions", args)["ok"])
        self.assertEqual(self.executor.execute("search_attractions", args)["error"]["code"], "REPEATED_CALL")
        for _ in range(3):
            self.executor.execute_text("invalid json")
        self.assertEqual(len(self.executor.events), 5)
        self.assertEqual(self.executor.execute_text("invalid json")["error"]["code"], "CALL_LIMIT")
        self.assertEqual(len(self.executor.events), 5)

    def test_invalid_json_and_unknown_tool(self):
        self.assertEqual(self.executor.execute_text('<tool_call>{"name":"search_attractions","arguments":{}</tool_call>')["error"]["code"], "INVALID_TOOL_JSON")
        self.assertEqual(self.executor.execute("run_shell", {})["error"]["code"], "UNKNOWN_TOOL")

    def test_timeout_is_explicit_without_sleep(self):
        clock = iter([0.0, 2.0])
        executor = ToolExecutor(self.store, self.task, clock=lambda: next(clock), timeout_seconds=1)
        self.assertEqual(executor.execute("search_attractions", {"city": "北京"})["error"]["code"], "TIMEOUT")
        self.assertEqual(executor.execute("get_attraction", {"ids": ["BJ0001"]})["error"]["code"], "SESSION_CLOSED")

    def test_session_call_cap_cannot_be_configured_above_five(self):
        with self.assertRaises(ValueError):
            ToolExecutor(self.store, self.task, max_calls=6)

    def test_name_lookup_prefers_exact_match_and_can_explain_over_budget_poi(self):
        pois = self.store.all()
        pois[0]["name"], pois[1]["name"] = "模拟景点珍宝馆", "模拟景点"
        store = SnapshotStore(pois, [self.store.leg(a["id"], b["id"]) for a in pois for b in pois if a != b], self.store.metadata)
        executor = ToolExecutor(store, fixture_task(budget_cents=0))
        result = executor.execute("search_attractions", {"city": "北京", "query": "模拟景点", "limit": 1})
        self.assertEqual(result["attractions"][0]["id"], "BJ0002")
        self.assertGreater(result["attractions"][0]["price"], 0)
        empty = executor.execute("search_attractions", {"city": "北京", "query": "不存在的名字"})
        self.assertEqual(empty["attractions"], [])

    def test_search_is_stable_bounded_and_exclusion_aware(self):
        task = fixture_task(excluded_ids=("BJ0001",))
        executor = ToolExecutor(self.store, task)
        result = executor.execute("search_attractions", {"city": "北京", "limit": 5, "max_price": 0})
        self.assertEqual([r["id"] for r in result["attractions"]], ["BJ0003"])
        empty = ToolExecutor(self.store, self.task).execute("search_attractions", {"city": "北京", "categories": ["art"]})
        self.assertEqual(empty["attractions"], [])
        self.assertEqual(self.executor.execute("search_attractions", {"city": "上海"})["error"]["code"], "UNSUPPORTED_CITY")

    def test_success_has_actual_events_and_defensive_copies(self):
        self.assertTrue(self.create()["ok"])
        events = self.executor.events
        events[0]["result"]["itinerary"]["cost"]["total"] = 0
        self.assertEqual(self.executor.events[0]["result"]["itinerary"]["cost"]["total"], 3500)


class DataTests(unittest.TestCase):
    def test_decimal_money_and_missing(self):
        self.assertEqual(yuan_to_cents("0"), 0)
        self.assertEqual(yuan_to_cents("19.99"), 1999)
        self.assertIsNone(yuan_to_cents(""))
        for value in ["-1", "0.001", "NaN", "Infinity"]:
            with self.assertRaises((ValueError, InvalidOperation)):
                yuan_to_cents(value)
        self.assertEqual(hours_to_minutes("0.5"), 30)
        self.assertEqual(hours_to_minutes("0.333"), 20)

    def test_task_schema_rejects_inconsistent_constraints(self):
        for values in [{"end_time": "08:00"}, {"min_stops": 4, "max_stops": 2}, {"budget_cents": 1.1}, {"start_time": "09:99"}]:
            with self.assertRaises(ValidationError):
                fixture_task(**values)

    def test_snapshot_rebuild_is_byte_identical_and_has_provenance(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as temp:
            a, b = Path(temp) / "a", Path(temp) / "b"
            first, second = build_snapshot(a), build_snapshot(b)
            self.assertEqual(first, second)
            self.assertEqual(file_sha(a / "travel.sqlite"), file_sha(b / "travel.sqlite"))
            self.assertEqual(first["selected_rows"], 100)
            self.assertEqual(first["legs"], 9900)
            store = SnapshotStore.from_sqlite(a / "travel.sqlite")
            self.assertEqual(len(store.all()), 100)
            for poi in store.all():
                self.assertTrue(poi["source_revision"])
                self.assertIsNone(poi["source_updated_at"])
                self.assertEqual(poi["coordinate_crs"], "unspecified_by_source")


if __name__ == "__main__":
    unittest.main()
