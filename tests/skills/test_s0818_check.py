import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0818" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0818_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": {},
    "expected": {
        "clinic": "Harbor Animal Clinic",
        "scheduled_appointments": 2,
        "payments_total": 245.75,
        "budget_remaining": 549.25,
        "reconciliation": "reconciled",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0818Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_missing_key_fails(self):
        bad = dict(CASE["expected"])
        del bad["budget_remaining"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_clinic_fails(self):
        bad = dict(CASE["expected"], clinic="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], scheduled_appointments="2")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_reconciliation_fails(self):
        bad = dict(CASE["expected"], reconciliation="mismatch")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(check_runtime({}, "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
