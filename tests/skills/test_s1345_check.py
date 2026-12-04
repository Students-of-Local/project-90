import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1345" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1345_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

GOOD = {
    "project_id": "PRJ-1032", "site": "Ridgeline County Sector 4",
    "report_date": "2026-02-10", "percent_complete": 64.3,
    "completed_items": 9, "open_items": 5, "status": "at_risk",
    "next_milestone": "2026-03-02",
}
CASE = {"input": "x", "expected": GOOD}


class S1345CheckTest(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_fenced_or_prose_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + json.dumps(GOOD) + "\n```"))

    def test_string_integer_fails(self):
        bad = dict(GOOD, completed_items="9")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(GOOD, status="on_track")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_percent_with_sign_fails(self):
        bad = dict(GOOD, percent_complete="64.3%")
        self.assertTrue(check_runtime("x", json.dumps(bad)))

    def test_bad_date_format_fails(self):
        bad = dict(GOOD, report_date="10 Feb 2026")
        self.assertTrue(check_runtime("x", json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
