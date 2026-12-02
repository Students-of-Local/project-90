import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0579" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0579_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Household size: 3. Monthly gross income: 2450 dollars. Program income limit for 3 persons: 2600 dollars.",
    "expected": {"eligible": True, "monthly_income": 2450, "income_limit": 2600, "reason": "income_at_or_below_limit"},
}
GOOD = '{"eligible": true, "monthly_income": 2450, "income_limit": 2600, "reason": "income_at_or_below_limit"}'


class TestS0579Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_eligibility_fails(self):
        bad = GOOD.replace("true", "false")
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace("2450", "\"2450\"")
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_reason_fails(self):
        bad = GOOD.replace("income_at_or_below_limit", "income_above_limit")
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
