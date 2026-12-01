import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0116" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0116_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {"input": "base 1000, substandard, surcharge 20%, endorsements: flood rider",
        "expected": {"adjusted_value": 800.0, "endorsements": ["flood rider"]}}


class TestS0116(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, '{"adjusted_value": 800.0, "endorsements": ["flood rider"]}'), [])

    def test_wrong_value_fails(self):
        self.assertTrue(chk.check_grade(CASE, '{"adjusted_value": 801.0, "endorsements": ["flood rider"]}'))

    def test_wrong_endorsement_fails(self):
        self.assertTrue(chk.check_grade(CASE, '{"adjusted_value": 800.0, "endorsements": ["x"]}'))

    def test_extra_key_fails(self):
        self.assertTrue(chk.check_grade(CASE, '{"adjusted_value": 800.0, "endorsements": [], "note": 1}'))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
