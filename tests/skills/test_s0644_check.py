import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0644" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0644_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Student Ilona Varga; 26 of 30 sessions attended; ...",
    "expected": {
        "student": "Ilona Varga",
        "attendance_rate_percent": 86.7,
        "course_score_percent": 73.7,
        "letter_grade": "C",
        "record_status": "incomplete",
    },
}

GOOD = json.dumps({"student": "Ilona Varga", "attendance_rate_percent": 86.7, "course_score_percent": 73.7, "letter_grade": "C", "record_status": "incomplete"})


class TestS0644Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_letter_fails(self):
        bad = json.dumps({"student": "Ilona Varga", "attendance_rate_percent": 86.7, "course_score_percent": 73.7, "letter_grade": "B", "record_status": "incomplete"})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_status_fails(self):
        bad = json.dumps({"student": "Ilona Varga", "attendance_rate_percent": 86.7, "course_score_percent": 73.7, "letter_grade": "C", "record_status": "complete"})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({"student": "Ilona Varga", "attendance_rate_percent": "86.7", "course_score_percent": 73.7, "letter_grade": "C", "record_status": "incomplete"})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
