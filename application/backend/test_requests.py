"""Request parsing is a review aid, not hidden route generation."""
import unittest

from application.backend.requests import parse_request, request_from_task
from source_code.environment.schema import TaskSpec
from source_code.tests.test_environment import fixture_store, fixture_task


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.store = fixture_store()

    def test_explicit_money_time_count_are_exact(self):
        row = parse_request(self.store, "北京，9:00到18:00，预算30.01元，安排3个景点，偏好历史文化。")
        self.assertEqual(row["issues"], [])
        self.assertEqual(row["constraints"]["budget_cents"], 3001)
        self.assertEqual(row["constraints"]["start_time"], "09:00")
        self.assertEqual(row["constraints"]["max_stops"], 3)
        self.assertTrue(row["requires_review"])

    def test_missing_ambiguous_fields_are_not_guessed(self):
        for text in ["帮我规划北京", "北京09:00到18:00，预算20元或30元，2个景点", "上海09:00到18:00，预算300元，2个景点",
                     "北京09:00到18:00，预算300.001元，2个景点", "北京09:00到18:00，预算- 3元，2个景点",
                     "北京09:00到18:00，预算3,000元，2个景点", "北京09:00到18:00，预算300元，12个景点",
                     "北京09:00到18:00，预算300元，2到4个景点"]:
            self.assertTrue(parse_request(self.store, text)["issues"])

    def test_impossible_time_window_is_rejected_by_schema(self):
        self.assertTrue(parse_request(self.store, "北京18:00到09:00，预算300元，2个景点")["issues"])

    def test_mandatory_excluded_are_explicit_user_constraints(self):
        row = parse_request(self.store, "北京09:00到18:00，预算300元，2个景点。必须去模拟景点1，不要安排模拟景点2。")
        self.assertEqual(row["constraints"]["required_ids"], ["BJ0001"])
        self.assertEqual(row["constraints"]["excluded_ids"], ["BJ0002"])
        self.assertNotIn("ids", row)

    def test_normalized_request_uses_authoritative_fields(self):
        task = fixture_task(required_ids=("BJ0001",), excluded_ids=("BJ0003",), preferences=("art",))
        text = request_from_task(self.store, task)
        self.assertIn("35.00元", text)
        self.assertIn("09:00到10:10", text)
        self.assertIn("必须去模拟景点1", text)
        self.assertIn("不要安排模拟景点3", text)
        self.assertIn("艺术展馆", text)
        self.assertNotIn("BJ000", text)


if __name__ == "__main__":
    unittest.main()
