import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0472" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0472_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Test set Bench A reported 2026-03-14 gave readings 10, 12, 14, 16 volts.",
    "expected": {
        "measurement_set": "Bench A",
        "unit": "volts",
        "reporting_date": "2026-03-14",
        "count": 4,
        "mean": 13.0,
        "minimum": 10.0,
        "maximum": 16.0,
        "chart": {"y_label": "volts", "values": [10.0, 12.0, 14.0, 16.0]},
    },
}

GOOD = {
    "measurement_set": "Bench A",
    "unit": "volts",
    "reporting_date": "2026-03-14",
    "count": 4,
    "mean": 13.0,
    "minimum": 10.0,
    "maximum": 16.0,
    "chart": {"type": "bar", "x_label": "Reading index", "y_label": "volts", "values": [10.0, 12.0, 14.0, 16.0]},
}


def _out(obj):
    return json.dumps(obj)


class TestS0472Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _out(GOOD)), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_missing_key_fails(self):
        bad = dict(GOOD)
        del bad["mean"]
        self.assertTrue(check_grade(CASE, _out(bad)))

    def test_string_number_fails(self):
        bad = dict(GOOD, count="4")
        self.assertTrue(check_grade(CASE, _out(bad)))

    def test_wrong_mean_fails(self):
        bad = dict(GOOD, mean=13.1)
        self.assertTrue(check_grade(CASE, _out(bad)))

    def test_bad_date_fails(self):
        bad = dict(GOOD, reporting_date="14/03/2026")
        self.assertTrue(check_grade(CASE, _out(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + _out(GOOD) + "\n```"))


if __name__ == "__main__":
    unittest.main()
