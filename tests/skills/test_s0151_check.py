import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0151" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0151_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

INPUT = "sale 20.00\nsale 15.50\nexpense 5.25\nrefund 4.00"
EXPECTED = {"revenue": 31.50, "sales_count": 2, "expenses": 5.25, "net": 26.25}
CASE = {"input": INPUT, "expected": EXPECTED}
GOOD = '{"revenue": 31.50, "sales_count": 2, "expenses": 5.25, "net": 26.25}'


class TestS0151Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_revenue_fails(self):
        bad = GOOD.replace("31.50", "35.50")
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_string_count_fails(self):
        bad = GOOD.replace("\"sales_count\": 2", "\"sales_count\": \"2\"")
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = GOOD[:-1] + ", \"x\": 1}"
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_one_char_change_fails(self):
        bad = GOOD.replace("26.25", "26.26")
        self.assertTrue(mod.check_grade(CASE, bad))


if __name__ == "__main__":
    unittest.main()
