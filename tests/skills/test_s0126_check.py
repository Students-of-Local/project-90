import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0126" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0126_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

GOOD = {
    "institution": "Harbor Savings Bank",
    "total_assets": 46600000,
    "total_liabilities": 43800000,
    "net_interest_income": 1340000,
    "net_income_before_tax": 630000,
    "balance_sheet_reconciles": "yes",
    "loan_review_status": "exceptions_noted",
}
CASE = {"input": "x", "expected": GOOD}


class S0126Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, json.dumps(GOOD)), [])

    def test_string_number_fails(self):
        bad = dict(GOOD, total_assets="46600000")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_reconcile_fails(self):
        bad = dict(GOOD, balance_sheet_reconciles="no")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_fence_fails(self):
        self.assertTrue(chk.check_runtime("x", "```json\n" + json.dumps(GOOD) + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_runtime("x", ""))


if __name__ == "__main__":
    unittest.main()
