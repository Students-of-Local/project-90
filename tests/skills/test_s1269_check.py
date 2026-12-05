import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1269" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1269_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "policy_number": "POL-40217",
    "change_needed": "yes",
    "change_type": "coverage_increase",
    "new_limit_usd": 400000,
    "new_deductible_usd": 500,
    "new_annual_premium_usd": 1327.5,
    "premium_difference_usd": 147.5,
}
CASE = {"input": "...", "expected": EXPECTED}


class S1269CheckTests(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_wrong_limit_fails(self):
        bad = dict(EXPECTED, new_limit_usd="400000")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_premium_fails(self):
        bad = dict(EXPECTED, new_annual_premium_usd=1327.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_policy_case_fails(self):
        bad = dict(EXPECTED, policy_number="pol-40217")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_change_needed_inconsistent_fails(self):
        bad = dict(EXPECTED, change_needed="no")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
