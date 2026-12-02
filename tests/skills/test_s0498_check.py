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

CASE = {
    "input": "Compute earth curvature correction for a 1000 m sight.",
    "expected": {"computation": "curvature_correction", "value": 0.0785, "unit": "m"},
}


class TestS0498(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps({"computation": "curvature_correction", "value": 0.0785, "unit": "m"})
        self.assertEqual(check_runtime(CASE["input"], out), [])
        self.assertEqual(check_grade(CASE, out), [])

    def test_fence_fails(self):
        out = '```json\n{"computation": "curvature_correction", "value": 0.0785, "unit": "m"}\n```'
        self.assertTrue(check_runtime(CASE["input"], out))

    def test_wrong_value_fails(self):
        bad = json.dumps({"computation": "curvature_correction", "value": 0.0781, "unit": "m"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_unit_fails(self):
        bad = json.dumps({"computation": "curvature_correction", "value": 0.0785, "unit": "ft"})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_value_fails(self):
        bad = json.dumps({"computation": "curvature_correction", "value": "0.0785", "unit": "m"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_extra_key_fails(self):
        bad = json.dumps({"computation": "curvature_correction", "value": 0.0785, "unit": "m", "note": "x"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
