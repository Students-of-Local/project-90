import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0598" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0598_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Commitment TC-2024-0417 ...",
    "expected": {
        "commitment_no": "TC-2024-0417",
        "parcel_id": "APN 123-45-678",
        "vested_owner": "Harbor Supply Co",
        "policy_amount": 233000,
        "exceptions": ["Easement for utilities recorded in Book 12 Page 40"],
        "requirements": ["Payoff letter from First Ridge Bank"],
        "status": "open_items",
    },
}


class S0598CheckTest(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_wrong_amount_fails(self):
        bad = dict(CASE["expected"], policy_amount="233000")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], status="clear")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
