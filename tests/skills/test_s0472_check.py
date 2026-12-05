import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0472" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check_s0472", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Title: Relay Coil Resistance Study. Series: Coil Set B. Unit: ohm. Readings: 12.5, 13.0, 12.8, 14.1. Chart: bar chart.",
    "expected": {
        "report_title": "Relay Coil Resistance Study",
        "sample_count": 4,
        "mean_value": 13.1,
        "max_value": 14.1,
        "min_value": 12.5,
        "unit": "ohm",
        "chart_type": "bar",
        "chart_series_label": "Coil Set B",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0472(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_mean_fails(self):
        bad = dict(CASE["expected"], mean_value=12.0)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(CASE["expected"], sample_count="4")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_title_case_change_fails(self):
        bad = dict(CASE["expected"], report_title="relay coil resistance study")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_unit_fails(self):
        bad = dict(CASE["expected"], unit="volt")
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
