import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0153" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0153", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Project Harbor Supply Co lane 4. Items: Forklift lease 2 at 1500.0; Dock labor 10 at 45.5. Escalation 3%. Periods 2.",
    "expected": {
        "project": "Harbor Supply Co lane 4",
        "base_total": 3455.0,
        "projected_total": 7224.06,
        "period_costs": [{"period": 1, "cost": 3558.65}, {"period": 2, "cost": 3665.41}],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0153Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"])
        bad["projected_total"] = 7224.07
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_project_case_fails(self):
        bad = dict(CASE["expected"])
        bad["project"] = "harbor supply co lane 4"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
