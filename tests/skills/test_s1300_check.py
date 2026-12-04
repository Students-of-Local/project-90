import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1300" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1300_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Maren Holloway, household 3, income 41,250, limit 52000",
    "expected": {
        "participant_name": "Maren Holloway",
        "household_size": 3,
        "annual_income": 41250,
        "income_limit": 52000,
        "percent_of_limit": 79.3,
        "eligibility": "eligible",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1300Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_string_household_size_fails(self):
        bad = dict(CASE["expected"], household_size="3")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_eligibility_fails(self):
        bad = dict(CASE["expected"], eligibility="ineligible")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_name_case_fails(self):
        bad = dict(CASE["expected"], participant_name="maren holloway")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
