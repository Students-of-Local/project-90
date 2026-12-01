import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "rate-metrics" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("rate_metrics_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "On-time delivery: 188 of 200 orders shipped on time. Compute the on-time delivery rate.",
    "expected": {"metric": "on_time_delivery_rate", "value": 94.0, "unit": "percent"},
}


class RateMetricsCheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        good = json.dumps({"metric": "on_time_delivery_rate", "value": 94.0, "unit": "percent"})
        self.assertEqual(check_runtime(CASE["input"], good), [])
        self.assertEqual(check_grade(CASE, good), [])

    def test_fenced_output_fails(self):
        bad = "```json\n{\"metric\": \"on_time_delivery_rate\", \"value\": 94.0, \"unit\": \"percent\"}\n```"
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_string_value_fails(self):
        bad = json.dumps({"metric": "on_time_delivery_rate", "value": "94.0", "unit": "percent"})
        self.assertTrue(check_grade(CASE, bad))

    def test_fraction_instead_of_percent_fails(self):
        bad = json.dumps({"metric": "on_time_delivery_rate", "value": 0.94, "unit": "percent"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_unit_fails(self):
        bad = json.dumps({"metric": "on_time_delivery_rate", "value": 94.0, "unit": "ratio"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_extra_key_fails(self):
        bad = json.dumps({"metric": "on_time_delivery_rate", "value": 94.0, "unit": "percent", "note": "x"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
