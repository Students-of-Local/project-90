import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0498" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0498", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "station": "Alder Knoll",
    "curvature_refraction_correction_m": -0.1051,
    "atmospheric_scale_correction_ppm": -2.31,
    "traverse_misclosure_m": 0.0,
    "adjusted_azimuth_deg": 225.0,
    "level_run_elevation_m": 210.55,
}
CASE = {"input": {}, "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0498Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_string_number_fails(self):
        bad = json.dumps(dict(EXPECTED, traverse_misclosure_m="0.0"))
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_value_fails(self):
        bad = json.dumps(dict(EXPECTED, level_run_elevation_m=210.56))
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_runtime({}, ""))


if __name__ == "__main__":
    unittest.main()
