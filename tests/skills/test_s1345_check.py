import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1345" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1345_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Project PRJ-4471-TW at Ridgeback Site 7 ...",
    "expected": {
        "project_id": "PRJ-4471-TW",
        "site_name": "Ridgeback Site 7",
        "phase": "erection",
        "percent_complete": 60.0,
        "milestones_done": 6,
        "milestones_total": 10,
        "schedule_variance_days": -3,
        "schedule_status": "behind",
        "next_action": "escalate_delay",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1345Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], schedule_status="on_schedule")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], milestones_done="6")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_capitalization_fails(self):
        bad = dict(CASE["expected"], site_name="ridgeback site 7")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(chk.check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
