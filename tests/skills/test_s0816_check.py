import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0816" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0816_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Patient Mara Velinski...",
    "expected": {
        "patient_name": "Mara Velinski",
        "visit_date": "2026-02-11",
        "summary": "Fundal height consistent with dates; no edema.",
        "next_visit_days": 14,
    },
}


class TestS0816Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_wrong_name_case_fails(self):
        bad = dict(CASE["expected"], patient_name="mara velinski")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_days_as_string_fails(self):
        bad = dict(CASE["expected"], next_visit_days="14")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(CASE["expected"], visit_date="11/02/2026")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], medications=[])
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
