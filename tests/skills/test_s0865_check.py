import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0865" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0865_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "Facility Harbor Research Vivarium. Care report. 48 animals. 132 recorded, 6 missing. Signed 2026-03-14.",
    "expected": {
        "facility": "Harbor Research Vivarium",
        "record_type": "care_report",
        "animal_count": 48,
        "total_entries": 138,
        "completion_status": "incomplete",
        "sign_off_date": "2026-03-14",
    },
}


class TestS0865(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_entries=132)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], animal_count="48")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], completion_status="complete")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
