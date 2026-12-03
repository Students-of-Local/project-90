import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0822" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0822", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

EXPECTED = {
    "subject_name": "Orrin Vautrin",
    "subject_type": "research_subject",
    "scanner": "Quillon 3T Scanner",
    "prep_start_time": "2026-03-14T08:45:00Z",
    "start_time": "2026-03-14T09:00:00Z",
    "end_time": "2026-03-14T09:45:00Z",
}
CASE = {"input": "x", "expected": EXPECTED}


class TestS0822(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_missing_field_fails(self):
        bad = dict(EXPECTED)
        del bad["end_time"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_time_fails(self):
        bad = dict(EXPECTED, end_time="2026-03-14T09:44:00Z")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(EXPECTED, subject_type=1)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_field_fails(self):
        bad = dict(EXPECTED, notes="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_grade(CASE, "not json"))


if __name__ == "__main__":
    unittest.main()
