import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0412" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0412_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Unit: Bench Analyzer 4. Interval 90 days. Next due day 100. Current day 20.",
    "expected": {"unit_name": "Bench Analyzer 4", "interval_days": 90, "next_due_day": 100, "status": "current"},
}

GOOD = '{"unit_name": "Bench Analyzer 4", "interval_days": 90, "next_due_day": 100, "status": "current"}'


class TestS0412(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = GOOD.replace("current", "overdue")
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace("90", '"90"')
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
