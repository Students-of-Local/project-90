import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1089" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1089_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Case CS-20417 ...",
    "expected": {
        "case_id": "CS-20417",
        "customer_name": "Dana Reyes",
        "problem_category": "billing",
        "change_verified": "yes",
        "changes_applied": 2,
        "changes_required": 2,
        "days_to_resolve": 3,
        "follow_up_date": "2026-03-19",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1089Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_verified_fails(self):
        bad = dict(CASE["expected"], change_verified="partial")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(CASE["expected"], changes_applied="2")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_name_case_fails(self):
        bad = dict(CASE["expected"], customer_name="dana reyes")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(CASE["expected"], follow_up_date="2026-3-19")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
