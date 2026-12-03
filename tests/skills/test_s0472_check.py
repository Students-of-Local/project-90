import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0472" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0472", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Relay Panel Calibration Summary ...",
    "expected": {
        "report_title": "Relay Panel Calibration Summary",
        "sample_count": 3,
        "mean": 12.0,
        "chart": {"chart_type": "bar", "labels": ["Bench A", "Bench B", "Bench C"], "values": [10.0, 12.0, 14.0]},
    },
}


class TestS0472Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, self.good()), [])

    def test_wrong_mean_fails(self):
        bad = dict(CASE["expected"], mean=11.0)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_type_fails(self):
        bad = dict(CASE["expected"], sample_count="3")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
