import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0338" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0338_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Project: Metro Core Upgrade. Planned finish day 30, actual finish day 28. Budget 90000, actual cost 88500.",
    "expected": {
        "project": "Metro Core Upgrade",
        "schedule_variance_days": -2,
        "budget_variance": -1500.0,
        "cost_control_status": "under_budget",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0338(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.dumps(dict(CASE["expected"], cost_control_status="over_budget"))
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_days_type_fails(self):
        bad = json.dumps(dict(CASE["expected"], schedule_variance_days="-2"))
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_project_changed_fails(self):
        bad = json.dumps(dict(CASE["expected"], project="x"))
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_junk_appended_fails(self):
        self.assertTrue(chk.check_grade(CASE, GOOD + " extra"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
