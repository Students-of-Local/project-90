import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1345" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1345_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

EXPECTED = {
    "project_id": "PRJ-4471",
    "site": "Ridgeline Tower 12",
    "percent_complete": 70.0,
    "milestones_completed": 7,
    "milestones_total": 10,
    "status": "on_track",
}
CASE = {"input": "x", "expected": EXPECTED}


class T(unittest.TestCase):
    def test_good(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_bad_status(self):
        bad = dict(EXPECTED, status="delayed")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_site_case(self):
        bad = dict(EXPECTED, site="ridgeline tower 12")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number(self):
        bad = dict(EXPECTED, milestones_total="10")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_not_json(self):
        self.assertTrue(check_grade(CASE, "not json"))


if __name__ == "__main__":
    unittest.main()
