import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1329" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1329_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "unit_id": "CV-4471",
    "test_results": [{"test_name": "Seat leakage", "reading": 2.5, "status": "pass"}],
    "materials_used": [{"material": "Gasket set", "quantity": 2}, {"material": "Packing ring", "quantity": 4}],
    "total_material_quantity": 6,
    "repairs_made": [{"repair": "Replaced actuator diaphragm", "completed": "yes"}],
}
CASE = {"input": "unused", "expected": EXPECTED}


class TestS1329Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_missing_key_fails(self):
        bad = dict(EXPECTED)
        del bad["repairs_made"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total_material_quantity=7)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, test_results=[{"test_name": "Seat leakage", "reading": 2.5, "status": "fail"}])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_completed_fails(self):
        bad = dict(EXPECTED, repairs_made=[{"repair": "Replaced actuator diaphragm", "completed": "no"}])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_quantity_as_string_fails(self):
        bad = dict(EXPECTED, total_material_quantity="6")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime("x", ""))


if __name__ == "__main__":
    unittest.main()
