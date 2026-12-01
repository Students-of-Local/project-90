import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0853" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0853_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "patient_name": "Mara Vance", "drug_name": "Cefalexin", "strength_mg": 250,
    "dose_units": 1, "frequency_per_day": 4, "quantity": 40, "refills": 1,
    "prescriber_name": "Dr. Hal Kestrel",
}
CASE = {"input": "Rx for Mara Vance ...", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0853(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_string_strength_fails(self):
        bad = dict(EXPECTED, strength_mg="250")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_drug_fails(self):
        bad = dict(EXPECTED, drug_name="Cefalexin ")
        bad["drug_name"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_float_integer_field_fails(self):
        bad = dict(EXPECTED, quantity=40.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
