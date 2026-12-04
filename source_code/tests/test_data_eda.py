"""Guard against misleading EDA denominators, missing-value fills and fake events."""
import json
from pathlib import Path
import tempfile
import unittest

from source_code.common import file_sha
from source_code.data_pipeline.audit_data import cleaning_profile, numeric_profile, task_profile, tool_rows, verify_files


class DataEDATests(unittest.TestCase):
    def test_zero_is_observed_and_missing_is_separate(self):
        stats = numeric_profile([None, 0, 10, 20])
        self.assertEqual((stats["observed"],stats["missing"],stats["zero"],stats["p50"]),(3,1,1,10))
        with self.assertRaises(ValueError):
            numeric_profile([float("nan")])

    def test_selection_does_not_call_scope_exclusions_bad_records(self):
        profile = cleaning_profile([{"status":s} for s in ["outside_bbox","category_outside_mvp","eligible_not_selected","selected"]])
        self.assertEqual([r["rows"] for r in profile["stages"]],[4,3,2,1])
        with self.assertRaises(ValueError):
            cleaning_profile([{"status":"invalid"}])

    def test_shared_groups_and_overlapping_constraints_have_separate_denominators(self):
        spec={"min_stops":2,"required_ids":["A"],"excluded_ids":["B"],"preferences":["culture","art"],"budget_cents":0,"start_time":"09:00","end_time":"10:00"}
        stats=task_profile([{"group_id":"g","kind":"regular","spec":spec} for _ in range(2)])
        self.assertEqual((stats["tasks"],stats["groups"],stats["with_required"],stats["with_exclusions"]),(2,1,2,2))
        self.assertEqual(sum(stats["preference_counts"].values()),4)

    def test_intentional_negative_response_retained_as_expert_data(self):
        call={"role":"assistant","tool_calls":json.dumps([{"function":{"name":"get_attraction","arguments":{"ids":["unknown"]}}}])}
        response={"role":"tool","content":json.dumps({"ok":False,"error":{"code":"UNKNOWN_ID"}})}
        event=tool_rows([call,response],"task","train","repair")[0]
        self.assertEqual((event["ok"],event["response_code"],event["producer"]),(False,"UNKNOWN_ID","offline_expert_not_model"))
        for messages in [[response],[call],[call,call]]:
            with self.assertRaises(ValueError): tool_rows(messages,"task","train","repair")

    def test_modified_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name)/"input.csv";path.write_text("original\n")
            expected={path.name:file_sha(path)}
            verify_files(name,expected)
            path.write_text("changed\n")
            with self.assertRaisesRegex(ValueError,"hash mismatch"): verify_files(name,expected)


if __name__ == "__main__":
    unittest.main()
