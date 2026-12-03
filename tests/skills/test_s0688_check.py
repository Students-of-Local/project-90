import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0688" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0688_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {
    "student_id": "STU-40817",
    "name": "Mara Lindqvist",
    "program": "Welding Technology",
    "status": "active",
    "attendance_rate_percent": 92.2,
    "record_complete": True,
}
CASE = {"input": "packet", "expected": EXPECTED}


class TestS0688(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, status="withdrawn")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_rate_fails(self):
        bad = dict(EXPECTED, attendance_rate_percent=50.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, attendance_rate_percent="92.2")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, extra=1)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
