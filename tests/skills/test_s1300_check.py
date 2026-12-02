import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1300" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1300_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


CASE = {
    "input": "Applicant Maria Lindqvist, household of 3, gross annual income $41,250, program limit for 3 persons $52,000.",
    "expected": {
        "applicant_name": "Maria Lindqvist",
        "household_size": 3,
        "gross_annual_income": 41250,
        "income_limit": 52000,
        "verified_income_eligible": True,
        "eligibility_status": "eligible",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1300Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_boolean_fails(self):
        bad = dict(CASE["expected"], verified_income_eligible=False, eligibility_status="not_eligible")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], household_size="3")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = dict(CASE["expected"], applicant_name="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, GOOD + " done"))

    def test_runtime_flags_inconsistent_status(self):
        bad = dict(CASE["expected"], eligibility_status="not_eligible")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
