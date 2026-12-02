import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s1025" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1025_check", _path)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Dana Whitfield applied to the Community Literacy Track. She meets eligibility. Seats remaining: 2. Preferred contact: email.",
    "expected": {
        "applicant": "Dana Whitfield",
        "program": "Community Literacy Track",
        "status": "accepted",
        "notify_via": "email",
        "notice": "Enrollment confirmed.",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1025Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], status="waitlisted")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_notice_fails(self):
        bad = dict(CASE["expected"], notice="Added to waitlist.")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_case_changed_fails(self):
        bad = dict(CASE["expected"], applicant="dana whitfield")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], extra="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
