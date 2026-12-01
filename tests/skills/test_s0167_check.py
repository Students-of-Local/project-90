import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0167" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0167_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade


class TestS0167Check(unittest.TestCase):
    def setUp(self):
        self.case = {
            "input": "Shipment SH-1001, declared value 2500.00 USD, duty rate 4.5%, flat fee 25.00 USD.",
            "expected": {"shipment_id": "SH-1001", "duty_owed": 137.5},
        }

    def test_valid_passes(self):
        good = '{"shipment_id": "SH-1001", "duty_owed": 137.5, "currency": "USD"}'
        self.assertEqual(check_grade(self.case, good), [])

    def test_wrong_value_fails(self):
        bad = '{"shipment_id": "SH-1001", "duty_owed": 137.6, "currency": "USD"}'
        self.assertTrue(check_grade(self.case, bad))

    def test_string_number_fails(self):
        bad = '{"shipment_id": "SH-1001", "duty_owed": "137.5", "currency": "USD"}'
        self.assertTrue(check_grade(self.case, bad))

    def test_fenced_output_fails(self):
        bad = '```json\n{"shipment_id": "SH-1001", "duty_owed": 137.5, "currency": "USD"}\n```'
        self.assertTrue(check_grade(self.case, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(self.case, ""))


if __name__ == "__main__":
    unittest.main()
