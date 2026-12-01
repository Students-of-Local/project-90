import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0144" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0144_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

EXPECTED = {
    "subject": "Your order has shipped",
    "order_id": "ORD-1001",
    "customer_name": "Alex Morgan",
    "ship_date": "2026-03-14",
    "carrier": "Northwind Express",
    "tracking_number": "NW998877",
    "total": 42.5,
}
CASE = {"input": "facts", "expected": EXPECTED}


class TestS0144Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_missing_key_fails(self):
        bad = dict(EXPECTED)
        del bad["carrier"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_subject_fails(self):
        bad = dict(EXPECTED, subject="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_total_as_string_fails(self):
        bad = dict(EXPECTED, total="42.5")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(EXPECTED, ship_date="14/03/2026")
        self.assertTrue(check_runtime("facts", json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, body="hello")
        self.assertTrue(check_runtime("facts", json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
