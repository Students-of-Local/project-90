import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0204" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0204_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Account SW-4417, Harbor Supply Co, commercial, 233,000 gallons at $6.25 per 1000, 3 units at $1200.00, no prior balance.",
    "expected": {
        "account_id": "SW-4417",
        "customer_name": "Harbor Supply Co",
        "class": "commercial",
        "sewer_service_charge": 1456.25,
        "capacity_fee_total": 3600.0,
        "total_due": 5056.25,
    },
}

GOOD = json.dumps(CASE["expected"])


class S0204CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_number_fails(self):
        bad = dict(CASE["expected"], total_due=5056.26 + 1)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total_due="5056.25")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_name_fails(self):
        bad = dict(CASE["expected"], customer_name="Harbor Supply")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_class_fails(self):
        bad = dict(CASE["expected"], **{"class": "within"})
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
