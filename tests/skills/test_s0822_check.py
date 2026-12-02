import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0822" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0822", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {"patient_name": "Harbor Supply Co", "scan_type": "research", "date": "2026-03-14", "start_time": "2026-03-14T09:00:00Z", "duration_minutes": 45, "room": "MRI-2"}
CASE = {"input": "x", "expected": EXPECTED}


class TestS0822(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_time_fails(self):
        bad = dict(EXPECTED, start_time="2026-03-14T10:00:00Z")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_duration_fails(self):
        bad = dict(EXPECTED, duration_minutes="45")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
