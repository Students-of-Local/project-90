import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1363" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1363_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "machine": "Drum Roaster 2",
    "product_type": "roasted",
    "product_name": "Almond Batch",
    "input_weight_kg": 120.5,
    "output_weight_kg": 104.2,
    "units_processed": 14,
    "start_time": "2026-01-01T06:15:00Z",
    "end_time": "2026-01-01T07:40:00Z",
    "processing_minutes": 85,
    "setpoint_temp_c": 160.0,
}
CASE = {"input": "log", "expected": EXPECTED}


class S1363CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_minutes_fails(self):
        bad = dict(EXPECTED, processing_minutes=84)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_product_type_fails(self):
        bad = dict(EXPECTED, product_type="baked")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, units_processed="14")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n{}\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
