import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0997" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0997_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

EXPECTED = {
    "customer_name": "Harbor Supply Co",
    "product_name": "Spectrum Gas Analyzer X200",
    "estimated_delivery_date": "2026-03-03",
    "delivery_status": "on_schedule",
    "warranty_end_date": "2028-03-03",
    "warranty_months": 24,
    "service_contract": "extended",
    "service_contract_end_date": "2029-03-03",
}
CASE = {"input": "x", "expected": EXPECTED}


class TestS0997Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_date_fails(self):
        bad = dict(EXPECTED, estimated_delivery_date="2026-03-04")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_month_fails(self):
        bad = dict(EXPECTED, warranty_months="24")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_altered_fails(self):
        bad = dict(EXPECTED, customer_name="harbor supply co")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_runtime("x", ""))


if __name__ == "__main__":
    unittest.main()
