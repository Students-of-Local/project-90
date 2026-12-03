import importlib.util
import json
import unittest
from pathlib import Path

_CHECK = Path(__file__).resolve().parents[2] / "skills" / "s0218" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0218_check", _CHECK)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "project status extract",
    "expected": {
        "project_name": "Harbor Supply Co Migration",
        "as_of_date": "2026-03-10",
        "milestones": [
            {"milestone_name": "Requirements signoff", "status": "late",
             "deliverable_name": "Requirements document", "deliverable_complete": True},
            {"milestone_name": "Vendor integration", "status": "pending",
             "deliverable_name": "Integration report", "deliverable_complete": False},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0218Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_missing_key_fails(self):
        bad = dict(CASE["expected"])
        del bad["as_of_date"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["milestones"][0]["status"] = "on_time"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_boolean_fails(self):
        bad = json.loads(GOOD)
        bad["milestones"][0]["deliverable_complete"] = "true"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_renamed_milestone_fails(self):
        bad = json.loads(GOOD)
        bad["milestones"][1]["milestone_name"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_milestone_fails(self):
        bad = json.loads(GOOD)
        bad["milestones"].pop()
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
