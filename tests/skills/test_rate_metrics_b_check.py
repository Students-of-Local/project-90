import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "rate-metrics-b" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("rate_metrics_b_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "On-time delivery rate: 47 of 50 deliveries arrived on time.",
    "expected": {
        "metric": "On-time delivery rate",
        "formula": "on-time deliveries / total deliveries x 100",
        "numerator": 47,
        "denominator": 50,
        "result": 94.00,
        "unit": "%",
    },
}

GOOD = json.dumps(CASE["expected"])


class RateMetricsBCheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_numeric_string_fails(self):
        bad = dict(CASE["expected"], numerator="47")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_result_fails(self):
        bad = dict(CASE["expected"], result=93.99)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_text_field_changed_fails(self):
        bad = dict(CASE["expected"], metric="x")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in CASE["expected"].items() if k != "unit"}
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="extra")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(chk.check_grade(CASE, GOOD + " done"))


if __name__ == "__main__":
    unittest.main()
