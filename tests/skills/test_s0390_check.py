import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0390" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0390_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Part BRK-204, steel bracket, length 152.4 mm, tolerance +/-0.05 mm.",
    "expected": {"part_number": "BRK-204", "material": "steel", "length_mm": 152.4, "tolerance_mm": 0.05},
}


class TestS0390Check(unittest.TestCase):
    def test_valid_passes(self):
        out = '{"part_number": "BRK-204", "material": "steel", "length_mm": 152.4, "tolerance_mm": 0.05}'
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_string_number_fails(self):
        out = '{"part_number": "BRK-204", "material": "steel", "length_mm": "152.4", "tolerance_mm": 0.05}'
        self.assertTrue(check.check_grade(CASE, out))

    def test_wrong_part_fails(self):
        out = '{"part_number": "x", "material": "steel", "length_mm": 152.4, "tolerance_mm": 0.05}'
        self.assertTrue(check.check_grade(CASE, out))

    def test_extra_key_fails(self):
        out = '{"part_number": "BRK-204", "material": "steel", "length_mm": 152.4, "tolerance_mm": 0.05, "x": 1}'
        self.assertTrue(check.check_grade(CASE, out))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
