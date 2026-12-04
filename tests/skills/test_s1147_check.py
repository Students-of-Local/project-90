import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1147" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1147_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "check cash",
    "expected": {
        "patron_name": "Maren Oduya",
        "transaction_type": "check_cash",
        "approved_amount": 4000.0,
        "fee_amount": 100.0,
        "net_cash_paid": 3900.0,
        "disposition": "approved",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1147(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_fee_fails(self):
        bad = dict(CASE["expected"], fee_amount=120.0)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_amount_fails(self):
        bad = dict(CASE["expected"], approved_amount="4000")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(mod.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
