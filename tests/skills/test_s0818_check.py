import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0818" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0818_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Jordan Vale paid $85.50 for the dental visit.",
    "expected": {"action": "accept_payment", "client": "Jordan Vale", "amount": 85.5},
}


class TestS0818(unittest.TestCase):
    def test_valid_passes(self):
        out = '{"action": "accept_payment", "client": "Jordan Vale", "amount": 85.5}'
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_wrong_action_fails(self):
        out = '{"action": "budget_entry", "client": "Jordan Vale", "amount": 85.5}'
        self.assertTrue(check.check_grade(CASE, out))

    def test_amount_as_string_fails(self):
        out = '{"action": "accept_payment", "client": "Jordan Vale", "amount": "85.5"}'
        self.assertTrue(check.check_grade(CASE, out))

    def test_fenced_output_fails(self):
        out = '```json\n{"action": "accept_payment", "client": "Jordan Vale", "amount": 85.5}\n```'
        self.assertTrue(check.check_grade(CASE, out))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
