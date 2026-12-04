import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0841" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0841_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "record_number": "MR-20418",
    "patient_name": "Lena Ortega",
    "visit_date": "2026-03-14",
    "visit_type": "office_visit",
    "diagnoses": [{"description": "Type 2 diabetes mellitus", "status": "chronic"}],
    "treatments": [{"treatment": "Metformin 500 mg", "quantity": 60}],
}
CASE = {"input": "chart text", "expected": EXPECTED}


class S0841CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_quantity_type_fails(self):
        bad = dict(EXPECTED, treatments=[{"treatment": "Metformin 500 mg", "quantity": "60"}])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_name_case_fails(self):
        bad = dict(EXPECTED, patient_name="lena ortega")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_status_fails(self):
        bad = dict(EXPECTED, diagnoses=[{"description": "Type 2 diabetes mellitus", "status": "ongoing"}])
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in EXPECTED.items() if k != "visit_date"}
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
