import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0126" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0126_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Harbor Savings Bank ...",
    "expected": {
        "institution": "Harbor Savings Bank",
        "total_assets": 1000000,
        "total_liabilities": 900000,
        "net_operating_income": 20000,
        "loans_documented": 1,
        "loans_total": 2,
        "assets_match": "match",
        "liabilities_match": "match",
    },
}
GOOD = json.dumps(CASE["expected"])


class TestS0126Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total_assets="1000000")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_match_fails(self):
        bad = dict(CASE["expected"], assets_match="mismatch")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_off_by_one_fails(self):
        bad = dict(CASE["expected"], net_operating_income=20001)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_institution_fails(self):
        bad = dict(CASE["expected"], institution="harbor savings bank")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
