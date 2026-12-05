import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1436" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1436_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "Shipment SH-4471 from Harbor Supply Co: 1,200 units received, 84 rejected.",
    "expected": {"shipment_id": "SH-4471", "usable_count": 1116, "usable_percent": 93.0},
}


class TestS1436(unittest.TestCase):
    def test_valid_passes(self):
        out = '{"shipment_id": "SH-4471", "usable_count": 1116, "usable_percent": 93.0}'
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_count_fails(self):
        bad = '{"shipment_id": "SH-4471", "usable_count": 1200, "usable_percent": 93.0}'
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_percent_fails(self):
        bad = '{"shipment_id": "SH-4471", "usable_count": 1116, "usable_percent": 9.3}'
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = '{"shipment_id": "SH-4471", "usable_count": "1116", "usable_percent": 93.0}'
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_id_fails(self):
        bad = '{"shipment_id": "sh-4471", "usable_count": 1116, "usable_percent": 93.0}'
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
