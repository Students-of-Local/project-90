import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0551" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0551_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade


EXPECTED = {
    "sensor": "Harbor Scan Unit",
    "correction_status": "corrected",
    "corrections": [
        {"band": "B1", "raw_value": 233000.0, "corrected_value": 253260.8696, "skew_offset": 12.0, "atmospheric_factor": 0.92},
    ],
}
CASE = {"input": "x", "expected": EXPECTED}


class S0551CheckTest(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_sensor_case_fails(self):
        bad = dict(EXPECTED, sensor="harbor scan unit")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_one_char_changed_in_number_fails(self):
        bad = json.loads(self.good())
        bad["corrections"][0]["corrected_value"] = 253260.8690
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_number_as_string_fails(self):
        bad = json.loads(self.good())
        bad["corrections"][0]["raw_value"] = "233000"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(self.good())
        bad["note"] = "x"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_bad_status_fails(self):
        bad = json.loads(self.good())
        bad["correction_status"] = "maybe"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
