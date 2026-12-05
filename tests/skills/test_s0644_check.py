import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0644" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0644_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "course_code": "GEO 210",
    "term": "Fall 2025",
    "students": [
        {
            "name": "Mara Ostrovsky",
            "attendance_rate_percent": 87.5,
            "grade_percent": 86.25,
            "missing_records": ["enrollment_form", "advising_note"],
        }
    ],
    "missing_records": [],
}
CASE = {"input": "...", "expected": EXPECTED}


class S0644CheckTest(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_percent_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["students"][0]["grade_percent"] = 86.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_percent_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["students"][0]["attendance_rate_percent"] = "87.5"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))

    def test_changed_name_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["students"][0]["name"] = "Mara ostrovsky"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
