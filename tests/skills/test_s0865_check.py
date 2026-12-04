import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0865" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0865_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {
    "report_title": "Animal Census Report",
    "facility": "Harbor Supply Co",
    "total_animals": 7,
    "rooms": [
        {"room": "Room 4B", "animal_count": 3},
        {"room": "Room 2A", "animal_count": 4},
    ],
}
CASE = {"input": "census text", "expected": EXPECTED}


class TestS0865Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total_animals=8)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_facility_fails(self):
        bad = dict(EXPECTED, facility="harbor supply co")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(EXPECTED, total_animals="7")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
