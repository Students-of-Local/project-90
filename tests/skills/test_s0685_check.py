import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0685" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0685_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Student STU-1203, currently enrolled. All 5 fields present. Attendance 172, daily sum 172. 14 valid grades.",
    "expected": {
        "student_id": "STU-1203",
        "record_status": "complete_and_accurate",
        "missing_fields": ["none"],
        "inaccurate_fields": ["none"],
        "corrections": 0,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0685Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], record_status="incomplete")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_corrections_fails(self):
        bad = dict(CASE["expected"], corrections="0")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
