import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0218" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0218_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade


CASE = {
    "input": "Project: Harbor Upgrade. Design sign-off was delivered on or before its planned date. Pilot build came after the planned date.",
    "expected": {
        "project": "Harbor Upgrade",
        "milestones": [
            {"name": "Design sign-off", "status": "on_time"},
            {"name": "Pilot build", "status": "late"},
        ],
        "on_time_count": 1,
        "late_count": 1,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0218Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_count_fails(self):
        bad = dict(CASE["expected"], late_count=2)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(CASE["expected"], on_time_count="1")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["milestones"][1]["status"] = "on_time"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, GOOD + " extra"))


if __name__ == "__main__":
    unittest.main()
