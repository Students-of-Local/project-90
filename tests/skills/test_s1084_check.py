import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1084" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1084_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "ignored",
    "expected": {
        "customer_name": "Maria Okonkwo",
        "account_number": "CHK-70412",
        "statement_date": "2026-02-28",
        "discrepancy_total": 86.25,
        "unpaid_total": 212.0,
        "amount_owed": 1541.75,
        "mailing_method": "first_class",
        "mail_date": "2026-03-02",
    },
}


class TestS1084Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertFalse(mod.check_grade(CASE, self.good()))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], amount_owed=1500.0)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], unpaid_total="212.0")
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
