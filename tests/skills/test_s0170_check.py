import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0170" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0170_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Period: FY2025 Q3\nRecovery Drill Completion: target minimum 12, actual 10.\nBackup Failure Rate: target maximum 2, actual 1.",
    "expected": {
        "report_period": "FY2025 Q3",
        "overall_status": "partially_achieved",
        "objectives": [
            {"objective": "Recovery Drill Completion", "target": 12, "actual": 10, "variance": -2, "status": "missed"},
            {"objective": "Backup Failure Rate", "target": 2, "actual": 1, "variance": -1, "status": "achieved"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0170Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fence_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["objectives"][0]["status"] = "achieved"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_objective_fails(self):
        bad = json.loads(GOOD)
        bad["objectives"] = bad["objectives"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["objectives"][0]["target"] = "12"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
