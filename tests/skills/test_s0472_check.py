import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0472" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0472", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "log",
    "expected": {
        "report_title": "Panel Load Test Report",
        "summary_statistic": {"label": "mean", "value": 13.25},
        "chart": {"chart_type": "bar", "x_label": "Circuit", "y_label": "Load (A)"},
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0472(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_value_fails(self):
        bad = json.dumps({**CASE["expected"], "summary_statistic": {"label": "mean", "value": 13.2}})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_title_fails(self):
        bad = json.dumps({**CASE["expected"], "report_title": "x"})
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_string_value_fails(self):
        bad = json.dumps({**CASE["expected"], "summary_statistic": {"label": "mean", "value": "13.25"}})
        self.assertTrue(check.check_grade(CASE, bad))


if __name__ == "__main__":
    unittest.main()
