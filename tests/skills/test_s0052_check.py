import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0052" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0052_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "budget_id: BUD-114 currency: USD",
    "expected": {
        "budget_id": "BUD-114",
        "currency": "USD",
        "total_planned": 7500,
        "total_disbursed": 2000,
        "remaining": 5500,
        "percent_used": 26.67,
    },
}
GOOD = '{"budget_id": "BUD-114", "currency": "USD", "total_planned": 7500, "total_disbursed": 2000, "remaining": 5500, "percent_used": 26.67}'


class TestS0052(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fenced_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_string_number_fails(self):
        bad = GOOD.replace("7500", "\"7500\"")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_value_fails(self):
        bad = GOOD.replace("5500", "5501")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = GOOD[:-1] + ", \"note\": \"x\"}"
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
