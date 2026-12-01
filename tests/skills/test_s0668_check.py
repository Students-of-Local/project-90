import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0668" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0668_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Student Lee Morgan in Statistics 110 held 10 sessions and attended 9. Assignment score 80, exam score 70.",
    "expected": {
        "student": "Lee Morgan",
        "course": "Statistics 110",
        "attendance": {"sessions_held": 10, "sessions_attended": 9, "attendance_rate_percent": 90.0},
        "final_grade": 74.0,
    },
}


class TestS0668(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_fraction_rate_fails(self):
        bad = json.loads(self.good())
        bad["attendance"]["attendance_rate_percent"] = 0.9
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_grade_fails(self):
        bad = json.loads(self.good())
        bad["final_grade"] = 75.0
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(self.good())
        bad["attendance"]["sessions_held"] = "10"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
