import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0170" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0170_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Period Q2 2026. Site recovery drills target 4 actual 4. Planned 1000 actual 1100.",
    "expected": {
        "period": "Q2 2026",
        "objectives": [{"name": "Site recovery drills", "target": 4, "actual": 4, "status": "met"}],
        "budget_planned": 1000,
        "budget_actual": 1100,
        "variance_percent": 10.0,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0170Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"])
        bad["objectives"] = [dict(bad["objectives"][0], status="not_met")]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_variance_fails(self):
        bad = dict(CASE["expected"], variance_percent=10.5)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
