import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0215" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0215_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Harbor Supply Co applied for a trade license...",
    "expected": {
        "applicant": "Harbor Supply Co",
        "license_type": "trade_license",
        "fee_due": 261.0,
        "amount_paid": 100.0,
        "balance_due": 161.0,
        "collection_status": "partially_paid",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0215Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_fee_fails(self):
        bad = dict(CASE["expected"], fee_due=250.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], fee_due="261.0")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], collection_status="paid_in_full")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
