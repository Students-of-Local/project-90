import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0167" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0167_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": {"value": 1000.00, "currency": "USD", "duty_rate": 5, "fee_rate": 0.3},
    "expected": {"duty_amount": 50.00, "fee_amount": 3.00, "total_owed": 53.00, "currency": "USD"},
}

GOOD = json.dumps(CASE["expected"])


class TestS0167Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_missing_field_fails(self):
        bad = dict(CASE["expected"])
        del bad["fee_amount"]
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], duty_amount="50.00")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_owed=60.00)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_currency_fails(self):
        bad = dict(CASE["expected"], currency="EUR")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_extra_field_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
