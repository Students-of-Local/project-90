import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1269" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1269_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Please raise the limit on policy POL-204417. Current premium 1,180.00, quoted premium 1,392.40, effective 2026-04-01.",
    "expected": {
        "change_needed": "yes",
        "change_type": "coverage_increase",
        "premium_effect": "increase",
        "premium_change_amount": 212.4,
        "coverage_effect": "broader",
        "effective_date": "2026-04-01",
    },
}

GOOD = '{"change_needed": "yes", "change_type": "coverage_increase", "premium_effect": "increase", "premium_change_amount": 212.4, "coverage_effect": "broader", "effective_date": "2026-04-01"}'


class TestS1269Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_change_type_fails(self):
        bad = GOOD.replace("coverage_increase", "coverage_decrease")
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace("212.4", "\"212.4\"")
        self.assertTrue(check.check_grade(CASE, bad))

    def test_markdown_fence_fails(self):
        self.assertTrue(check.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
