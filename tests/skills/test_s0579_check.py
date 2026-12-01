import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0579" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0579_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Household of 3, gross monthly income $2450.00, program limit $2800.00.",
    "expected": {"eligible": True, "monthly_income": 2450.0, "income_limit": 2800.0, "margin": 350.0},
}


class TestS0579Check(unittest.TestCase):
    def test_valid_passes(self):
        good = json.dumps({"eligible": True, "monthly_income": 2450.0, "income_limit": 2800.0, "margin": 350.0})
        self.assertEqual(check.check_grade(CASE, good), [])

    def test_wrong_boolean_fails(self):
        bad = json.dumps({"eligible": False, "monthly_income": 2450.0, "income_limit": 2800.0, "margin": 350.0})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_boolean_fails(self):
        bad = json.dumps({"eligible": "true", "monthly_income": 2450.0, "income_limit": 2800.0, "margin": 350.0})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_margin_fails(self):
        bad = json.dumps({"eligible": True, "monthly_income": 2450.0, "income_limit": 2800.0, "margin": 351.0})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({"eligible": True, "monthly_income": "2450.0", "income_limit": 2800.0, "margin": 350.0})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({"eligible": True, "monthly_income": 2450.0, "income_limit": 2800.0, "margin": 350.0, "note": "x"})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
