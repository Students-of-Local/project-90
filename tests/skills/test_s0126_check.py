import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0126" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0126_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "...",
    "expected": {
        "institution": "Harbor Savings Bank",
        "total_assets": 970000,
        "total_liabilities": 940000,
        "loan_review": [
            {"loan_id": "LN-1041", "documentation": "complete"},
            {"loan_id": "LN-1042", "documentation": "incomplete"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class S0126CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_assets=970001)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total_liabilities="940000")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_documentation_fails(self):
        bad = dict(CASE["expected"])
        bad["loan_review"] = [
            {"loan_id": "LN-1041", "documentation": "incomplete"},
            {"loan_id": "LN-1042", "documentation": "incomplete"},
        ]
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(mod.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
