import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0167" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0167_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Shipment SH-40821 ...",
    "expected": {"shipment_id": "SH-40821", "currency": "USD", "total_duty": 1792.5, "total_payment": 1792.5},
}


class TestS0167(unittest.TestCase):
    def test_valid_passes(self):
        good = json.dumps({"shipment_id": "SH-40821", "currency": "USD", "total_duty": 1792.5, "total_payment": 1792.5})
        self.assertEqual(check_grade(CASE, good), [])

    def test_wrong_total_fails(self):
        bad = json.dumps({"shipment_id": "SH-40821", "currency": "USD", "total_duty": 1700, "total_payment": 1792.5})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({"shipment_id": "SH-40821", "currency": "USD", "total_duty": "1792.5", "total_payment": 1792.5})
        self.assertTrue(check_grade(CASE, bad))

    def test_changed_id_fails(self):
        bad = json.dumps({"shipment_id": "x", "currency": "USD", "total_duty": 1792.5, "total_payment": 1792.5})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
