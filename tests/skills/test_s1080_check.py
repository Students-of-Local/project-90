import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1080" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1080_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Loan LN-40217 for Maren J. Oyelaran.",
    "expected": {
        "loan_id": "LN-40217",
        "customer_name": "Maren J. Oyelaran",
        "outstanding_principal": 10519.75,
        "next_due_date": "2025-07-05",
        "status": "current",
    },
}
GOOD = json.dumps(CASE["expected"])


class TestS1080Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_principal_fails(self):
        bad = dict(CASE["expected"], outstanding_principal=10519.0)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], status="delinquent")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
