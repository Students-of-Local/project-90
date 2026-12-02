import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0668" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0668_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "roster",
    "expected": {
        "course": "COMM 201 Public Speaking",
        "records": [
            {"name": "Harbor Supply Co", "attendance_rate": 87.5, "letter_grade": "B", "record_status": "complete"},
            {"name": "Ruth Okafor", "attendance_rate": 75.0, "letter_grade": "none", "record_status": "missing_grade"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0668Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_grade_fails(self):
        bad = json.loads(GOOD)
        bad["records"][0]["letter_grade"] = "A"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_rate_fails(self):
        bad = json.loads(GOOD)
        bad["records"][0]["attendance_rate"] = 88.5
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_invalid_letter_fails_runtime(self):
        bad = json.loads(GOOD)
        bad["records"][0]["letter_grade"] = "Q"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = json.loads(GOOD)
        del bad["course"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
