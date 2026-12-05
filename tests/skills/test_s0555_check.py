import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0555" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0555_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

EXPECTED = {"point_id": "FP-0412", "latitude": 41.8781, "longitude": -93.0977, "datum": "WGS84", "fix_quality": "rtk_fixed", "altitude_m": 262.4}
CASE = {"input": "record", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0555Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_sign_fails(self):
        bad = dict(EXPECTED, longitude=93.0977)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_point_id_changed_fails(self):
        bad = dict(EXPECTED, point_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, latitude="41.8781")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fences_fail(self):
        self.assertTrue(check_runtime("record", "```json\n" + GOOD + "\n```"))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
