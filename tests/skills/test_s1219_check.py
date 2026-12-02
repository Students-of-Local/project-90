import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s1219" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1219_check", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Shipment SHP-40817. Freight 1,250.50 prepaid. Insurance 84.25 collect.",
    "expected": {
        "shipment_ref": "SHP-40817",
        "total_payable": 1334.75,
        "payment_arrangements": [
            {"charge_type": "freight", "amount": 1250.5, "payment_method": "prepaid"},
            {"charge_type": "insurance", "amount": 84.25, "payment_method": "collect"},
        ],
    },
}


class TestS1219Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, self.good()), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_payable=1334.00)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_ref_case_fails(self):
        bad = dict(CASE["expected"], shipment_ref="shp-40817")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_bad_method_fails(self):
        bad = json.loads(self.good())
        bad["payment_arrangements"][0]["payment_method"] = "cash"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
