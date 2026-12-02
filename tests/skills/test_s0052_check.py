import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0052" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0052_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Study: Harbor Respiratory Trial. Appropriation 250000.",
    "expected": {
        "study_name": "Harbor Respiratory Trial",
        "total_planned": 180000,
        "total_disbursed": 182700,
        "remaining_balance": 67300,
        "over_budget": False,
        "lines": [
            {"category": "Site fees", "variance": -1500, "status": "under"},
            {"category": "Subject stipends", "variance": 4200, "status": "over"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0052Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad["total_planned"] = 180001
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(GOOD)
        bad["total_planned"] = "180000"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bool_vs_string_fails(self):
        bad = json.loads(GOOD)
        bad["over_budget"] = "false"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_status_fails(self):
        bad = json.loads(GOOD)
        bad["lines"][0]["status"] = "within"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
