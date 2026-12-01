import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0052" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0052_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Line Travel Reimbursement, travel, USD, planned 1000, actual 1150.",
    "expected": {
        "line_item": "Travel Reimbursement",
        "category": "travel",
        "currency": "USD",
        "planned": 1000,
        "actual": 1150,
        "variance": 150,
        "variance_percent": 15.0,
        "status": "over_budget",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0052Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_missing_key_fails(self):
        bad = json.loads(GOOD)
        del bad["status"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["planned"] = "1000"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["status"] = "under_budget"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
