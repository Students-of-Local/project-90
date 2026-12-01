import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0555" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0555_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Point A1 read by GPS receiver at lat 41.250000, lon -93.500000.",
    "expected": {
        "points": [{"label": "A1", "latitude": 41.25, "longitude": -93.5, "source": "gps"}],
        "datum": "WGS84",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0555Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_string_numbers_fail(self):
        bad = json.dumps({"points": [{"label": "A1", "latitude": "41.25", "longitude": -93.5, "source": "gps"}], "datum": "WGS84"})
        self.assertTrue(check_grade(CASE, bad))

    def test_swapped_coordinates_fail(self):
        bad = json.dumps({"points": [{"label": "A1", "latitude": -93.5, "longitude": 41.25, "source": "gps"}], "datum": "WGS84"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_label_fails(self):
        bad = json.dumps({"points": [{"label": "x", "latitude": 41.25, "longitude": -93.5, "source": "gps"}], "datum": "WGS84"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_source_fails(self):
        bad = json.dumps({"points": [{"label": "A1", "latitude": 41.25, "longitude": -93.5, "source": "remote_sensing"}], "datum": "WGS84"})
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({"points": [], "datum": "WGS84", "note": "x"})
        self.assertTrue(check_runtime(CASE["input"], bad))


if __name__ == "__main__":
    unittest.main()
