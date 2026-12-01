import importlib.util
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0498" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0498_check", _path)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade


class TestS0498(unittest.TestCase):
    case = {"input": "earth curvature at 1000 m", "expected": {"correction_type": "earth_curvature", "value": 0.078425, "unit": "m"}}

    def test_valid_passes(self):
        out = '{"correction_type": "earth_curvature", "value": 0.078425, "unit": "m"}'
        self.assertEqual(check_grade(self.case, out), [])

    def test_wrong_value_fails(self):
        bad = '{"correction_type": "earth_curvature", "value": 0.5, "unit": "m"}'
        self.assertTrue(check_grade(self.case, bad))

    def test_wrong_type_fails(self):
        bad = '{"correction_type": "earth_curvature", "value": "0.078425", "unit": "m"}'
        self.assertTrue(check_grade(self.case, bad))

    def test_fenced_output_fails(self):
        bad = '```json\n{"correction_type": "earth_curvature", "value": 0.078425, "unit": "m"}\n```'
        self.assertTrue(check_grade(self.case, bad))

    def test_extra_key_fails(self):
        bad = '{"correction_type": "earth_curvature", "value": 0.078425, "unit": "m", "note": "x"}'
        self.assertTrue(check_grade(self.case, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(self.case, ""))


if __name__ == "__main__":
    unittest.main()
