import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0551" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0551_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Sensor Ridge Array 7 raw 120.0 skew 0.05 atmos 0.02",
    "expected": {
        "sensor_id": "Ridge Array 7",
        "raw_value": 120.0,
        "skew_correction": 6.0,
        "atmospheric_correction": 2.4,
        "corrected_value": 111.6,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0551Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_sensor_id_fails(self):
        bad = json.dumps({**CASE["expected"], "sensor_id": "ridge array 7"})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_corrected_value_fails(self):
        bad = json.dumps({**CASE["expected"], "corrected_value": 111.7})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({**CASE["expected"], "raw_value": "120.0"})
        self.assertTrue(mod.check_runtime(CASE["input"], bad))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
