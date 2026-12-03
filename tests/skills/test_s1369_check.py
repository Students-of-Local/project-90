import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1369" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1369_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Work order WO-40217 for Harbor Steel 4130, brazing. Nominal length 250.5 mm, plus/minus 0.2 mm. Quantity 1,200 pieces. Due 2026-03-14. On schedule.",
    "expected": {
        "job_id": "WO-40217",
        "process": "brazing",
        "base_material": "Harbor Steel 4130",
        "part_length_mm": 250.5,
        "tolerance_mm": 0.2,
        "quantity": 1200,
        "due_date": "2026-03-14",
        "schedule_status": "on_schedule",
    },
}
GOOD = json.dumps(CASE["expected"])


class TestS1369Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_missing_field_fails(self):
        bad = dict(CASE["expected"])
        del bad["quantity"]
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_quantity_as_string_fails(self):
        bad = dict(CASE["expected"], quantity="1200")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_quantity_dropped_digit_fails(self):
        bad = dict(CASE["expected"], quantity=120)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_format_fails(self):
        bad = dict(CASE["expected"], due_date="03/14/2026")
        self.assertTrue(chk.check_runtime(CASE["input"], json.dumps(bad)))

    def test_wrong_material_case_fails(self):
        bad = dict(CASE["expected"], base_material="harbor steel 4130")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
