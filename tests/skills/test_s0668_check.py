import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0668" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0668_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "roster",
    "expected": {
        "course_code": "COMM 210",
        "records": [{"student_id": "S-1001", "attendance_rate": 90.0, "final_grade": "B"}],
    },
}

GOOD = '{"course_code": "COMM 210", "records": [{"student_id": "S-1001", "attendance_rate": 90.0, "final_grade": "B"}]}'


class TestS0668(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_grade_fails(self):
        bad = GOOD.replace('"B"', '"A"')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_rate_fails(self):
        bad = GOOD.replace("90.0", "85.0")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
