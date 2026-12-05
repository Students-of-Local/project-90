import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1345" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1345_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "project_id": "PRJ-2210",
    "project_name": "Marrowgate Backhaul",
    "site_name": "Fenwick Crest Tower 5",
    "report_date": "2026-04-02",
    "overall_percent_complete": 53.3,
    "milestones": [
        {"name": "Site survey", "status": "complete", "percent_complete": 100},
        {"name": "Mast erection", "status": "in_progress", "percent_complete": 60},
        {"name": "Radio commissioning", "status": "not_started", "percent_complete": 0},
    ],
    "open_items": ["Awaiting crane booking"],
}
CASE = {"input": "notes", "expected": EXPECTED}


class TestS1345Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_percent_fails(self):
        bad = dict(EXPECTED, overall_percent_complete=50.0)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["milestones"][0]["status"] = "in_progress"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(EXPECTED, report_date="04/02/2026")
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], "```json\n{}\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
