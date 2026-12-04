import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0052" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0052_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "Appropriation: Harbor Cardiac Trial ...",
    "expected": {
        "study": "Harbor Cardiac Trial",
        "lines": [
            {"line": "Site Staff Salaries", "planned": 120000, "disbursed": 118500, "remaining": 1500, "status": "under"},
            {"line": "Patient Travel", "planned": 9000, "disbursed": 9800, "remaining": -800, "status": "over"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class S0052CheckTests(unittest.TestCase):
    def test_correct_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["lines"][1]["status"] = "under"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["lines"][0]["planned"] = "120000"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_remaining_fails(self):
        bad = json.loads(GOOD)
        bad["lines"][0]["remaining"] = 1501
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
