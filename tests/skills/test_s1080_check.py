import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1080" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1080_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Loan account LN-40817, principal 25,000, payments posted 6,400, next due 2026-04-01, status current.",
    "expected": {"account_number": "LN-40817", "balance": 18600, "next_due_date": "2026-04-01", "status": "current"},
}

GOOD = '{"account_number": "LN-40817", "balance": 18600, "next_due_date": "2026-04-01", "status": "current"}'


class TestS1080Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_balance_fails(self):
        bad = GOOD.replace("18600", "18601")
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_status_fails(self):
        bad = GOOD.replace("current", "delinquent")
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_balance_fails(self):
        bad = GOOD.replace("18600", "\"18600\"")
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
