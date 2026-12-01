import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0170" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0170_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

EXPECTED = {
    "objective": "Recovery site readiness",
    "status": "partially_met",
    "target_value": 40,
    "actual_value": 36,
    "variance": -4,
    "achievement_pct": 90.0,
    "summary": "Objective partially met.",
}
CASE = {"input": "Objective: Recovery site readiness. Target: 40 sites. Actual: 36 sites.", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0170Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fence_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, target_value="40")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, status="met", summary="Objective met.")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_objective_fails(self):
        bad = dict(EXPECTED, objective="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bool_for_number_fails(self):
        bad = dict(EXPECTED, variance=True)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="extra")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, GOOD + " junk"))


if __name__ == "__main__":
    unittest.main()
