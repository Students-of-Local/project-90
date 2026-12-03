import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1147" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1147_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Patron: Maren Holloway, ID verified. Check $1500, bank clears. Advance $800 requested, daily limit $1000, card accepted.",
    "expected": {
        "patron_name": "Maren Holloway",
        "check_decision": "cashed",
        "advance_decision": "approved",
        "cash_paid": 2300,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1147Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_cash_fails(self):
        bad = json.dumps({**CASE["expected"], "cash_paid": 1500})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({**CASE["expected"], "cash_paid": "2300"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_decision_fails(self):
        bad = json.dumps({**CASE["expected"], "advance_decision": "denied"})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "note": "x"})
        self.assertTrue(check_runtime(CASE["input"], bad))


if __name__ == "__main__":
    unittest.main()
