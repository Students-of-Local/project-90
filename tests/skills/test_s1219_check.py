import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1219" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1219_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Shipment SHP-40817 payable to Harbor Freight Lines ...",
    "expected": {
        "shipment_ref": "SHP-40817",
        "payee": "Harbor Freight Lines",
        "total_payable": 1084.0,
        "payment_method": "wire",
        "lines": [
            {"charge_type": "freight", "amount_due": 1000.0},
            {"charge_type": "insurance", "amount_due": 84.0},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1219(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad["total_payable"] = 1000.0
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["total_payable"] = "1084.0"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_bad_method_fails(self):
        bad = json.loads(GOOD)
        bad["payment_method"] = "cash"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
