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

EXPECTED = {"applicant_name": "Maria Ortega", "complete": True, "accurate": True, "qualified": True, "status": "submitted"}
CASE = {"input": "application text", "expected": EXPECTED}


class TestS1249Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_boolean_fails(self):
        bad = dict(EXPECTED, qualified=False)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_boolean_fails(self):
        bad = dict(EXPECTED, complete="true")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_name_fails(self):
        bad = dict(EXPECTED, applicant_name="Maria Ortiz")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, status="withdrawn")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_prose_fails(self):
        self.assertTrue(check_runtime("x", "Here is the answer: " + json.dumps(EXPECTED)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
