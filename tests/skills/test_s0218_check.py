import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0218" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0218_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE_INPUT = "Milestone: Design sign-off | planned 2024-03-01 | actual 2024-03-04 | deliverable: done\nMilestone: Build complete | planned 2024-04-01 | actual | deliverable: in progress"
EXPECTED = {
    "milestones": [
        {"name": "Design sign-off", "status": "complete", "days_late": 3},
        {"name": "Build complete", "status": "on_track", "days_late": 0},
    ],
    "overall_status": "at_risk",
    "late_count": 0,
}
CASE = {"input": CASE_INPUT, "expected": EXPECTED}


class TestS0218Check(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_fence_fails(self):
        self.assertTrue(check_runtime(CASE_INPUT, "```json\n" + self.good() + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE_INPUT, ""))

    def test_wrong_name_fails(self):
        bad = json.loads(self.good())
        bad["milestones"][0]["name"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_days_late_as_string_fails(self):
        bad = json.loads(self.good())
        bad["milestones"][0]["days_late"] = "3"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_overall_fails(self):
        bad = json.loads(self.good())
        bad["overall_status"] = "late"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(self.good())
        bad["note"] = "extra"
        self.assertTrue(check_runtime(CASE_INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
