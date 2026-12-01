import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "rate-metrics" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("rate_metrics_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)


GOOD = json.dumps({"metric": "on-time delivery rate", "formula": "on-time deliveries / total deliveries * 100", "numerator": 180, "denominator": 200, "result": 90.0, "unit": "percent"})
CASE = {"input": "180 of 200 deliveries on time.", "expected": {"numerator": 180, "denominator": 200, "result": 90.0, "unit": "percent"}}


class RateMetricsCheckTests(unittest.TestCase):
    def test_valid_output_passes_runtime(self):
        self.assertEqual(chk.check_runtime(CASE["input"], GOOD), [])

    def test_valid_output_passes_grade(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_wrong_arithmetic_fails(self):
        bad = json.loads(GOOD)
        bad["result"] = 80.0
        self.assertTrue(chk.check_runtime(CASE["input"], json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["numerator"] = "180"
        self.assertTrue(chk.check_runtime(CASE["input"], json.dumps(bad)))

    def test_zero_denominator_fails(self):
        bad = json.loads(GOOD)
        bad["denominator"] = 0
        self.assertTrue(chk.check_runtime(CASE["input"], json.dumps(bad)))

    def test_wrong_expected_value_fails_grade(self):
        bad = json.loads(GOOD)
        bad["numerator"] = 170
        bad["result"] = 85.0
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_extra_prose_fails(self):
        self.assertTrue(chk.check_runtime(CASE["input"], "Here is the answer: " + GOOD))


if __name__ == "__main__":
    unittest.main()
