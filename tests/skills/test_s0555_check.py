import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0555" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0555_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "Plot P-14, GPS fix, WGS84, lat 41.235812 lon -93.614407.",
    "expected": {"plot_id": "P-14", "latitude": 41.235812, "longitude": -93.614407,
                 "datum": "WGS84", "source": "gps_fix"},
}
GOOD = json.dumps(CASE["expected"])


class TestS0555Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_plot_fails(self):
        bad = dict(CASE["expected"], plot_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_latitude_fails(self):
        bad = dict(CASE["expected"], latitude="41.235812")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_digit_fails(self):
        bad = dict(CASE["expected"], latitude=41.235819)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_datum_fails(self):
        bad = dict(CASE["expected"], datum="NAD83")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
