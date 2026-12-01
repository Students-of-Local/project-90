import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0059" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0059_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Area: Northfield basin. Turbidity 4.8 NTU, limit 4.0 NTU.",
    "expected": {"area": "Northfield basin", "metric": "quality", "status": "elevated", "value": 4.8, "unit": "NTU"},
}
GOOD = json.dumps(CASE["expected"])


class TestS0059(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_value_as_string_fails(self):
        bad = dict(CASE["expected"], value="4.8")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_metric_fails(self):
        bad = dict(CASE["expected"], metric="use")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], notes="x")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_value_off_by_one_digit_fails(self):
        bad = dict(CASE["expected"], value=4.1)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
