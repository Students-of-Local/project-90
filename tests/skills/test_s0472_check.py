import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0472" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0472_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Drafting group: Harbor Drafting Group. Measure: Coil Resistance (ohm). 4 samples; mean 12.5, min 11.0, max 14.0. Note: bar chart.",
    "expected": {
        "report_summary": "Harbor Drafting Group",
        "chart": {
            "kind": "bar",
            "title": "Coil Resistance",
            "x_label": "Sample",
            "y_label": "ohm",
            "series": [
                {"label": "mean", "value": 12.5},
                {"label": "min", "value": 11.0},
                {"label": "max", "value": 14.0},
            ],
        },
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0472Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_runtime(CASE["input"], ""))
        self.assertTrue(check.check_grade(CASE, ""))

    def test_sentinel_fails(self):
        bad = json.dumps({"report_summary": "N/A", "chart": CASE["expected"]["chart"]})
        self.assertTrue(check.check_runtime(CASE["input"], bad))
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_shape_fails(self):
        bad = json.dumps([1, 2, 3])
        self.assertTrue(check.check_runtime(CASE["input"], bad))
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_number_fails(self):
        obj = json.loads(GOOD)
        obj["chart"]["series"][0]["value"] = "12.5"
        self.assertTrue(check.check_grade(CASE, json.dumps(obj)))

    def test_changed_value_fails(self):
        obj = json.loads(GOOD)
        obj["chart"]["series"][1]["value"] = 11.3
        self.assertTrue(check.check_grade(CASE, json.dumps(obj)))

    def test_fences_fail(self):
        self.assertTrue(check.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
