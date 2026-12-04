import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0052" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0052_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Study HV-204 (USD)...",
    "expected": {
        "study": "Study HV-204",
        "currency": "USD",
        "appropriation": 250000,
        "total_planned": 128000,
        "total_disbursed": 104950,
        "remaining": 145050,
        "lines": [
            {"category": "Site Staff Salaries", "planned": 120000, "disbursed": 96500, "variance": 23500, "status": "under"},
            {"category": "Patient Travel", "planned": 8000, "disbursed": 8450, "variance": -450, "status": "over"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class S0052CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["lines"][0]["status"] = "on_budget"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad["total_disbursed"] = 104950.4
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["remaining"] = "145050"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
