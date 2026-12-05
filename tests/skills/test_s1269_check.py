import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1269" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1269_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Letter asks to raise coverage to 300000 from 200000 at 4 per 1000, premium 1200.",
    "expected": {
        "change_needed": "yes",
        "change_type": "coverage_increase",
        "premium_change_usd": 400.0,
        "new_annual_premium_usd": 1600.0,
        "effective_date": "2026-04-01",
        "coverage_effect": "broadened",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1269(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_enum_fails(self):
        bad = dict(CASE["expected"], coverage_effect="narrowed")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_premium_fails(self):
        bad = dict(CASE["expected"], premium_change_usd=401.0)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], premium_change_usd="400")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
