import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0158" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0158_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Policy: Harbor Retention Standard. Retention period: 730 days.",
    "expected": {
        "policy_name": "Harbor Retention Standard",
        "total_records": 2,
        "complete_count": 1,
        "incomplete_count": 0,
        "missing_fields_count": 1,
        "retention_breaches": 1,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0158Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_output_is_accepted(self):
        self.assertEqual(check_grade(CASE, "```json\n" + GOOD + "\n```"), [])

    def test_wrong_count_fails(self):
        bad = dict(CASE["expected"], complete_count=2)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_policy_name_fails(self):
        bad = dict(CASE["expected"], policy_name="harbor retention standard")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total_records="2")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bool_number_fails(self):
        bad = dict(CASE["expected"], retention_breaches=True)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], notes="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = dict(CASE["expected"])
        del bad["retention_breaches"]
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
