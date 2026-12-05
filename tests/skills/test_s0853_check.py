import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0853" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0853_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Patient: Maria Lopez. Rx: Amoxicillin 500 mg by mouth, qty 30, refills 2.",
    "expected": {
        "patient_name": "Maria Lopez",
        "drug_name": "Amoxicillin",
        "strength_mg": 500,
        "quantity": 30,
        "refills": 2,
        "prescriber_name": "Dr. Ellen Park",
        "written_date": "2026-03-14",
        "route": "oral",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0853Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_route_fails(self):
        bad = dict(CASE["expected"], route="topical")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_quantity_fails(self):
        bad = dict(CASE["expected"], quantity="30")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(CASE["expected"], written_date="03/14/2026")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
