import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0668" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0668_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Public Speaking Practicum records",
    "expected": {
        "course": "Public Speaking Practicum",
        "students": [
            {"name": "Ilse Varona", "attendance_percent": 90.0, "grade_percent": 86.2, "record_status": "complete"},
            {"name": "Tobin Ashgrove", "attendance_percent": 75.0, "grade_percent": 0.0, "record_status": "missing_grades"},
        ],
    },
}


class S0668CheckTest(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_name_case_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["students"][0]["name"] = "ilse varona"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["students"][1]["attendance_percent"] = "75.0"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_student_fails(self):
        bad = {"course": CASE["expected"]["course"], "students": CASE["expected"]["students"][:1]}
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
