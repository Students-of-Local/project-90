import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1345" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1345_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Project: Ridgeline Cell Upgrade. Site RL-0412. Install in progress. 62% complete.",
    "expected": {
        "project_name": "Ridgeline Cell Upgrade",
        "site_id": "RL-0412",
        "phase": "installation",
        "percent_complete": 62,
        "open_items": 4,
        "next_milestone_date": "2026-04-18",
    },
}

GOOD = json.dumps(CASE["expected"])


class S1345CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_bad_phase_fails(self):
        bad = dict(CASE["expected"], phase="closing")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_percent_fails(self):
        bad = dict(CASE["expected"], percent_complete="62")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_date_fails(self):
        bad = dict(CASE["expected"], next_milestone_date="2026-04-19")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_name_fails(self):
        bad = dict(CASE["expected"], project_name="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
