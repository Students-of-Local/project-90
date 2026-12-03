import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0498" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0498_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)


def _good():
    return {
        "project": "Harbor Ridge Survey",
        "curvature_correction_m": -0.0452,
        "atmospheric_correction_ppm": 0.0,
        "atmospheric_correction_m": 0.0,
        "traverse_misclosure_m": 0.0,
        "traverse_closure_ratio": 0.0,
        "adjusted_azimuths": [{"leg": "T1-T2", "adjusted_azimuth_deg": 45.0}],
        "level_run_misclosure_m": 0.0,
        "level_run_allowable_m": 0.012,
        "level_run_status": "within",
        "marker_offsets": [{"marker": "M-07", "offset_m": 0.04}],
    }


class S0498CheckTests(unittest.TestCase):
    def setUp(self):
        self.case = {"input": {}, "expected": _good()}

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(_good())), [])

    def test_bad_status_fails(self):
        bad = _good()
        bad["level_run_status"] = "exceeds"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_project_fails(self):
        bad = _good()
        bad["project"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_number_as_string_fails(self):
        bad = _good()
        bad["curvature_correction_m"] = "-0.0452"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))


if __name__ == "__main__":
    unittest.main()
