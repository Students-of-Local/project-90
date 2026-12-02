import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0204" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0204_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Residential account, metered 14.5 kgal, winter average 9.0 kgal, service rate 6.2, base charge 12.0, capacity rate 850.0, connection units 1.0.",
    "expected": {
        "customer_class": "residential",
        "billable_water_kgal": 9.0,
        "service_charge": 67.8,
        "capacity_fee": 850.0,
        "total_charge": 917.8,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0204Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_class_fails(self):
        bad = json.dumps(dict(CASE["expected"], customer_class="commercial"))
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps(dict(CASE["expected"], capacity_fee="850.0"))
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_total_fails(self):
        bad = json.dumps(dict(CASE["expected"], total_charge=917.9))
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_missing_key_fails(self):
        d = dict(CASE["expected"])
        del d["capacity_fee"]
        self.assertTrue(check_grade(CASE, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
