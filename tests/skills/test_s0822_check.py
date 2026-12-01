import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0822" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0822_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Research subject SUBJ-114 requests 2024-05-07 at 09:30 for 45 minutes on scanner A.",
    "expected": {
        "subject_id": "SUBJ-114",
        "subject_type": "research",
        "date": "2024-05-07",
        "start_time": "09:30",
        "duration_minutes": 45,
        "scanner": "scanner_a",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0822Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_string_duration_fails(self):
        bad = dict(CASE["expected"], duration_minutes="45")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_subject_fails(self):
        bad = dict(CASE["expected"], subject_id="x")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
