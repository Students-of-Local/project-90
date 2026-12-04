import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0668" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0668_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {
    "course": "COMM 210 Public Speaking",
    "term": "Fall 2025",
    "students": [
        {"student_id": "S-40718", "name": "Harbor Supply Co", "sessions_held": 20, "sessions_attended": 18,
         "attendance_rate": 94.74, "letter_grade": "B", "grade_points": 3.0, "record_status": "complete"},
        {"student_id": "S-40719", "name": "Maren Quill", "sessions_held": 20, "sessions_attended": 12,
         "attendance_rate": 60.0, "letter_grade": "W", "grade_points": 0.0, "record_status": "withdrawn"},
    ],
}
CASE = {"input": "unused", "expected": EXPECTED}


class S0668CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_grade_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["students"][0]["letter_grade"] = "B+"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_rate_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["students"][0]["attendance_rate"] = 94.7
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["students"][0]["sessions_held"] = "20"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_extra_key_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["extra"] = 1
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
