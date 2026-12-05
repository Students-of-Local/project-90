import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0533" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0533_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {
    "dataset_id": "DS-1203", "data_type": "microarray", "sample_count": 24,
    "quality_status": "pass", "mean_signal": 20.0, "detected_fraction": 0.775,
}
CASE = {"input": "x", "expected": EXPECTED}


class T(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, quality_status="warn")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, sample_count="24")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_percent_fraction_fails(self):
        bad = dict(EXPECTED, detected_fraction=77.5)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
