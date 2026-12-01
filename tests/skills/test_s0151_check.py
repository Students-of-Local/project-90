import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0151" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0151", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Lines: 2 units at 10.00 and 1 unit at 5.50. Refund of 3.00. Expenses of 4.00 and 1.25.",
    "expected": {"gross_sales": 25.5, "refunds": 3.0, "net_revenue": 22.5, "total_expenses": 5.25},
}

GOOD = json.dumps(CASE["expected"])


class TestS0151Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_missing_field_fails(self):
        bad = json.dumps({"gross_sales": 25.5, "refunds": 3.0, "net_revenue": 22.5})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({"gross_sales": "25.5", "refunds": 3.0, "net_revenue": 22.5, "total_expenses": 5.25})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_value_fails(self):
        bad = json.dumps({"gross_sales": 25.5, "refunds": 3.0, "net_revenue": 25.5, "total_expenses": 5.25})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        bad = "```json\n" + GOOD + "\n```"
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
