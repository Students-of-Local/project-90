import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1170" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1170_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Staff: Ilse Marrow 08:30-16:30. Task: Quarterly Vendor Reconciliation, due 2026-03-20, 6.5 hours, high priority.",
    "expected": {
        "schedule": [{"name": "Ilse Marrow", "shift_hours": 8.0}],
        "assignments": [{"title": "Quarterly Vendor Reconciliation", "due_date": "2026-03-20", "hours_needed": 6.5, "priority": "high", "days_until_due": 0}],
    },
}


class TestS1170Check(unittest.TestCase):
    def good(self):
        return json.loads(json.dumps(CASE["expected"]))

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(self.good())), [])

    def test_wrong_hours_fails(self):
        bad = self.good()
        bad["schedule"][0]["shift_hours"] = 7.5
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_priority_fails(self):
        bad = self.good()
        bad["assignments"][0]["priority"] = "low"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = self.good()
        bad["assignments"][0]["days_until_due"] = "0"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
