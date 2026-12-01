import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0052" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0052_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Study Alpha-12. Budget: personnel 50000, supplies 10000. Disbursements: personnel 20000, supplies 2500.",
    "expected": {
        "study": "Study Alpha-12",
        "total_budget": 60000,
        "total_disbursed": 22500,
        "remaining": 37500,
        "categories": [
            {"category": "personnel", "budgeted": 50000, "disbursed": 20000, "percent_used": 40.0},
            {"category": "supplies", "budgeted": 10000, "disbursed": 2500, "percent_used": 25.0},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0052(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_fenced_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_budget=60001)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total_budget="60000")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_percent_fails(self):
        bad = json.loads(GOOD)
        bad["categories"][0]["percent_used"] = 41.0
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(GOOD)
        bad["note"] = "x"
        self.assertTrue(chk.check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
