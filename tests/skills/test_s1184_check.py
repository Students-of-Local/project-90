import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1184" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1184_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Billing inquiry for Harbor Supply Co, ref HS-4471.",
    "expected": {
        "document_type": "billing_inquiry",
        "customer": "Harbor Supply Co",
        "reference_number": "HS-4471",
        "amount_due": 250.0,
        "amount_disputed": 250.0,
        "action_date": "2026-02-10",
        "priority": "routine",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1184Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_customer_fails(self):
        bad = dict(CASE["expected"], customer="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_amount_fails(self):
        bad = dict(CASE["expected"], amount_due="250.0")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="hi")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
