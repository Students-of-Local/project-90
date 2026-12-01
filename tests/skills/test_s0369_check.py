import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0369" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0369_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Control Privileged Access Review has mean time to respond of 4.0 hours against a maximum of 6.0 hours.",
    "expected": {
        "control": "Privileged Access Review",
        "indicator": "mean_time_to_respond_hours",
        "measured_value": 4.0,
        "target_value": 6.0,
        "meets_target": True,
        "assessment": "effective",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0369Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_boolean_fails(self):
        bad = dict(CASE["expected"], meets_target="true")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_assessment_fails(self):
        bad = dict(CASE["expected"], assessment="ineffective")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_fences_fail(self):
        self.assertTrue(check.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(check.check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
