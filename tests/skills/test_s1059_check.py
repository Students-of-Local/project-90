import importlib.util
import json
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s1059" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1059_check", _path)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {"payee": "Northgate Power", "payment_kind": "utility", "check_amount": 258.22, "due_date": "2026-02-28", "memo": "ACCT-88213"}
CASE = {"input": "x", "expected": EXPECTED}


class TestS1059Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_string_amount_fails(self):
        bad = dict(EXPECTED, check_amount="258.22")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_amount_fails(self):
        bad = dict(EXPECTED, check_amount=233.10)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_payee_fails(self):
        bad = dict(EXPECTED, payee="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="hi")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
