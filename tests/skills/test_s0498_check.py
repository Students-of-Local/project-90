import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0498" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0498_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "project_name": "Ridgeway Parcel 7",
    "earth_curvature_correction_m": 0.013,
    "atmospheric_refraction_correction_m": 0.002,
    "traverse_linear_misclosure_m": 0.0,
    "traverse_within_tolerance": True,
    "azimuths_deg": [45.25, 135.1],
    "level_run_misclosure_m": 0.005,
    "level_run_within_tolerance": True,
    "marker_offset_residuals_m": [0.012],
}
CASE = {"input": "packet", "expected": EXPECTED}


class TestS0498(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_not_json_fails(self):
        self.assertTrue(check_runtime("packet", "not json"))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, earth_curvature_correction_m="0.013")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bool_as_string_fails(self):
        bad = dict(EXPECTED, traverse_within_tolerance="true")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_one_char_changed_fails(self):
        bad = dict(EXPECTED, project_name="Ridgeway Parcel 8")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_numeric_drift_fails(self):
        bad = dict(EXPECTED, level_run_misclosure_m=0.0051)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_key_fails(self):
        bad = {k: v for k, v in EXPECTED.items() if k != "azimuths_deg"}
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
