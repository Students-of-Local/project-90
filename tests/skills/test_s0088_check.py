import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0088" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0088_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "irrelevant",
    "expected": {
        "entity": "Harbor Supply Co",
        "period_end": "2026-03-31",
        "net_cash_flow": 68000,
        "reserve_ratio_pct": 116.5,
        "reserve_status": "meets_requirement",
        "regulation": "Reg 12-B",
    },
}

GOOD = json.dumps(CASE["expected"])


class S0088CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fences_fail(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], reserve_status="below_requirement")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], net_cash_flow="68000")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_ratio_fails(self):
        bad = dict(CASE["expected"], reserve_ratio_pct=116.6)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
