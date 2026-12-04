"""Synthetic adversarial traces for honest task scoring and bounded inference."""
from copy import deepcopy
import json
import unittest

from source_code.common import compact
from source_code.environment.tools import ToolExecutor
from source_code.evaluation.controller import assess_final, final_from_tool, parse_final, repair_final, run_model
from source_code.evaluation.metrics import summarize, tool_counts
from source_code.tests.test_environment import fixture_store, fixture_task


CONFIG = {"max_tool_calls": 5, "max_assistant_turns": 6, "max_new_tokens_per_turn": 256,
          "max_generated_tokens": 1536, "max_context_tokens": 4096, "task_timeout_seconds": 120}


def call(name, args):
    return "<tool_call>" + compact({"name": name, "arguments": args}) + "</tool_call><|im_end|>"


ARGS = {"attraction_ids": ["BJ0001", "BJ0002"], "start_time": "09:00", "end_time": "10:10", "budget": 3500}
FINAL = {"status": "ok", "attraction_ids": ["BJ0001", "BJ0002"], "total_cost": 3500, "finish": "10:10"}


class ScriptedAdapter:
    def __init__(self, outputs, token_count=10):
        self.outputs, self.seen, self.token_count = iter(outputs), [], token_count

    def generate(self, messages, tools, max_new_tokens, max_context_tokens):
        self.seen.append(deepcopy(messages))
        text = next(self.outputs)
        count = min(max_new_tokens, self.token_count)
        return {"raw_output": text, "generated_tokens": count, "generated_token_ids": [1] * count,
                "input_tokens": 1, "prompt": compact(messages), "seconds": .001, "ended_with_eos": True}


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.store, self.task = fixture_store(), fixture_task()

    def run_script(self, outputs, config=None):
        adapter = ScriptedAdapter(outputs)
        return run_model(adapter, self.store, self.task, "explicitly simulated request", config or CONFIG), adapter

    def test_real_tool_result_is_required_for_success(self):
        result, _ = self.run_script([compact(FINAL)])
        self.assertFalse(result["assessment"]["valid"])
        result, adapter = self.run_script([call("create_itinerary", ARGS), compact(FINAL)])
        self.assertTrue(result["assessment"]["valid"])
        self.assertEqual(adapter.seen[0], [{"role": "system", "content": adapter.seen[0][0]["content"]},
                                          {"role": "user", "content": "explicitly simulated request"}])
        self.assertEqual(json.loads(adapter.seen[1][-1]["content"])["itinerary"]["ids"], FINAL["attraction_ids"])

    def test_budget_override_is_not_accepted(self):
        result, _ = self.run_script([call("create_itinerary", ARGS | {"budget": 99999}), compact(FINAL)])
        self.assertFalse(result["assessment"]["valid"])
        self.assertEqual(result["events"][0]["result"]["error"]["code"], "CONSTRAINT_MISMATCH")

    def test_misreported_cost_or_ids_fails_even_with_real_plan(self):
        for final in [FINAL | {"total_cost": 0}, FINAL | {"attraction_ids": ["BJ0002", "BJ0001"]}]:
            result, _ = self.run_script([call("create_itinerary", ARGS), compact(final)])
            self.assertFalse(result["assessment"]["valid"])

    def test_refusal_needs_actual_tool_proof(self):
        task = fixture_task(budget_cents=0)
        final = {"status": "infeasible", "reason": "budget", "suggestion": "Increase budget"}
        self.assertFalse(assess_final(self.store, task, final, [])["valid"])
        executor = ToolExecutor(self.store, task)
        result = executor.execute("create_itinerary", ARGS | {"budget": 0})
        self.assertEqual(final_from_tool(result)["reason"], "budget")
        self.assertTrue(assess_final(self.store, task, final, executor.events)["valid"])
        self.assertFalse(assess_final(self.store, task, final | {"reason": "time"}, executor.events)["valid"])

    def test_unknown_tool_and_malformed_tags_do_not_execute(self):
        for output in [call("unknown", {}), '<tool_call>{"name":"search_attractions"}']:
            result, _ = self.run_script([output])
            self.assertEqual(result["termination"], "INVALID_TOOL_JSON")
            self.assertEqual(result["events"], [])

    def test_tool_and_generated_token_budgets(self):
        text = call("search_attractions", {"city": "北京"})
        result, adapter = self.run_script([text] * 6)
        self.assertEqual(len(result["events"]), 5)
        self.assertEqual(len(adapter.seen), 6)
        self.assertEqual(result["termination"], "CALL_LIMIT")
        result, adapter = self.run_script([text] * 6, CONFIG | {"max_generated_tokens": 10})
        self.assertEqual(result["generated_tokens"], 10)
        self.assertEqual(len(adapter.seen), 1)
        self.assertEqual(result["termination"], "TOKEN_LIMIT")

    def test_system_repair_preserves_raw_trace_and_does_not_invent_route(self):
        original, _ = self.run_script([call("create_itinerary", ARGS), "malformed final"])
        before = deepcopy(original)
        repaired = repair_final(self.store, self.task, original)
        self.assertEqual(original, before)
        self.assertTrue(repaired["assessment"]["valid"])
        self.assertTrue(repaired["repair"]["applied"])
        self.assertEqual(repaired["final"], FINAL)
        self.assertEqual(repaired["events"], original["events"])
        self.assertEqual(repaired["generations"], original["generations"])
        unsupported, _ = self.run_script([compact(FINAL)])
        self.assertFalse(repair_final(self.store, self.task, unsupported)["assessment"]["valid"])

    def test_final_json_rejects_duplicate_keys_nonfinite_and_text(self):
        for text in ['{"status":"ok","status":"infeasible"}', '{"x":NaN}', 'prefix {"status":"ok"}', '[]']:
            self.assertIsNone(parse_final(text))
        self.assertEqual(parse_final("<think></think>" + compact(FINAL) + "<|im_end|>"), FINAL)

    def test_unknown_name_is_valid_json_but_not_valid_tool_name(self):
        counts = tool_counts({"generations": [{"raw_output": call("unknown", {})}]})
        self.assertEqual(counts["attempts"], 1)
        self.assertEqual(counts["json_valid"], 1)
        self.assertEqual(counts["known_name"], 0)

    def test_failures_remain_in_denominator(self):
        good, _ = self.run_script([call("create_itinerary", ARGS), compact(FINAL)])
        bad, _ = self.run_script(["unparseable"])
        good.update(task_id="good", mode="E2")
        bad.update(task_id="bad", mode="E2")
        labels = {key: {"feasible": True, "spec": self.task.model_dump(mode="json"), "kind": "regular"} for key in ["good", "bad"]}
        result = summarize([good, bad], labels)["E2"]
        self.assertEqual(result["feasible_task_success"], {"numerator": 1, "denominator": 2, "fraction": .5})
        self.assertEqual(result["infeasible_correct_refusal"]["denominator"], 0)
        self.assertIsNone(result["infeasible_correct_refusal"]["fraction"])


if __name__ == "__main__":
    unittest.main()
