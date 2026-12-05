import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0593" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0593_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "CLAIM CLM-4471 ...",
    "expected": {
        "recommendation": "ACCEPT",
        "claim_id": "CLM-4471",
        "controlling_rule": "Rule 7.2(b)",
        "deciding_fact": "eligibility",
        "settlement_offer": 1960,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0593Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_recommendation_fails(self):
        bad = dict(CASE["expected"], recommendation="REJECT")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_claim_id_case_fails(self):
        bad = dict(CASE["expected"], claim_id="clm-4471")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_offer_off_by_digit_fails(self):
        bad = dict(CASE["expected"], settlement_offer=1961.4)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], settlement_offer="1960")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
