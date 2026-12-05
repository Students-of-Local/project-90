import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1249" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1249_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Applicant Maren Tollis, Marriage License, 11 of 12 required fields complete, age 17, minimum age 18.",
    "expected": {
        "applicant_name": "Maren Tollis",
        "license_type": "Marriage License",
        "complete": "no",
        "accurate": "yes",
        "qualified": "no",
        "missing_fields": 1,
        "issues": ["incomplete_fields", "underage"],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1249Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_wrong_qualified_fails(self):
        bad = dict(CASE["expected"], qualified="yes")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_missing_fields_fails(self):
        bad = dict(CASE["expected"], missing_fields="1")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
