import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0880" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0880_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Booking BK-2291045 ...",
    "expected": {
        "full_name": "Winstead, Delora",
        "date_of_birth": "1988-04-17",
        "sex": "female",
        "booking_number": "BK-2291045",
        "charges": [
            {"statute": "PC 484(a)", "description": "Petty theft", "degree": "misdemeanor"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0880Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_bad_date_fails(self):
        bad = json.loads(GOOD)
        bad["date_of_birth"] = "04/17/1988"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_sex_fails(self):
        bad = json.loads(GOOD)
        bad["sex"] = "F"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_charge_fails(self):
        bad = json.loads(GOOD)
        bad["charges"] = []
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
