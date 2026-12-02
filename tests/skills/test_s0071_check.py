import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0071" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0071_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Period: Q2 2026. PM: 4 hours at 85 per hour, parts 120. Repair: 6 hours at 95 per hour, parts 1400.",
    "expected": {
        "period": "Q2 2026",
        "preventive_maintenance_cost": 460,
        "repair_cost": 1970,
        "total_cost": 2430,
        "currency": "USD",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0071(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_cost=2431)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], repair_cost="1970")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
