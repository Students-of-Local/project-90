import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0997" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0997_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {
    "customer_name": "Harbor Supply Co",
    "product_name": "Model QX-40 spectrometer",
    "estimated_delivery_date": "2026-01-31",
    "service_contract_end_date": "2027-01-31",
    "warranty_end_date": "2028-01-30",
    "warranty_status": "active",
}
CASE = {"input": "", "expected": EXPECTED}


class TestS0997Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_date_fails(self):
        bad = dict(EXPECTED, warranty_end_date="2028-01-31")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, warranty_status="expired")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_non_json_fails(self):
        self.assertTrue(check.check_grade(CASE, "not json"))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
