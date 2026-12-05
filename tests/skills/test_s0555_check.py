import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0555" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0555_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Survey log: point P-07, datum WGS84, lat 41.52837, lon -93.61204, RTK fixed, scene SCN-4471.",
    "expected": {
        "point": "P-07",
        "latitude": 41.52837,
        "longitude": -93.61204,
        "datum": "WGS84",
        "fix_quality": "rtk_fixed",
        "scene_id": "SCN-4471",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0555Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_swapped_coordinates_fail(self):
        bad = dict(CASE["expected"], latitude=-93.61204, longitude=41.52837)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_point_case_fails(self):
        bad = dict(CASE["expected"], point="p-07")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_latitude_fails(self):
        bad = dict(CASE["expected"], latitude="41.52837")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
