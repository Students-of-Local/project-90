import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0913" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0913_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "store": "Harbor Lane Cafe",
    "business_date": "2026-03-14",
    "cash_sales_total": 812.5,
    "card_sales_total": 1034.25,
    "total_receipts": 1871.75,
    "expected_cash": 997.5,
    "counted_cash": 1000,
    "variance": 2.5,
    "balance_status": "over",
}
CASE = {"input": "x", "expected": EXPECTED}


class TestS0913(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, balance_status="balanced")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, variance="2.5")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_store_case_fails(self):
        bad = dict(EXPECTED, store="harbor lane cafe")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
