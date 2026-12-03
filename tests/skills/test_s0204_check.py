import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0204" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0204_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Residential account. Metered use 8,500 gallons.",
    "expected": {
        "customer_class": "residential",
        "billable_thousand_gallons": 8.5,
        "base_charge": 22.5,
        "usage_charge": 54.4,
        "sewer_service_charge": 76.9,
        "capacity_fee": 3200.0,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0204Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_class_fails(self):
        bad = dict(CASE["expected"], customer_class="commercial")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_number_fails(self):
        bad = dict(CASE["expected"], usage_charge=54.5)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], base_charge="22.5")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = dict(CASE["expected"])
        del bad["capacity_fee"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
