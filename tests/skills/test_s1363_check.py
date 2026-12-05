import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1363" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1363_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

EXPECTED = {
    "machine_id": "RB-7",
    "product_type": "roasted",
    "product_name": "Harbor Blend Coffee",
    "weight_kg": 42.5,
    "amount_processed_units": 18,
    "processing_minutes": 65,
    "temperature_c": 215.0,
}
CASE = {"input": "Line log for RB-7 ...", "expected": EXPECTED}


class TestS1363Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_weight_fails(self):
        bad = dict(EXPECTED, weight_kg=42.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_product_type_fails(self):
        bad = dict(EXPECTED, product_type="baked")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, amount_processed_units="18")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_markdown_fence_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n{}\n```"))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, notes="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
