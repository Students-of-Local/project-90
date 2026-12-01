import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0052" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0052_check", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Currency: USD. Line items: rent planned 1000 disbursed 400; supplies planned 2500 disbursed 1250.",
    "expected": {
        "currency": "USD",
        "total_planned": 3500,
        "total_disbursed": 1650,
        "remaining_balance": 1850,
        "percent_used": 47.14,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0052Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_missing_key_fails(self):
        bad = json.dumps({k: v for k, v in CASE["expected"].items() if k != "percent_used"})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_currency_fails(self):
        d = dict(CASE["expected"], currency="x")
        self.assertTrue(check.check_grade(CASE, json.dumps(d)))

    def test_number_as_string_fails(self):
        d = dict(CASE["expected"], total_planned="3500")
        self.assertTrue(check.check_grade(CASE, json.dumps(d)))

    def test_wrong_value_fails(self):
        d = dict(CASE["expected"], remaining_balance=1851)
        self.assertTrue(check.check_grade(CASE, json.dumps(d)))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, GOOD + " extra"))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
