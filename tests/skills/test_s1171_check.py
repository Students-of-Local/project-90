import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1171" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1171_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Account: Harbor Supply Co.",
    "expected": {"account_name": "Harbor Supply Co", "balance": 1375.25, "commission": 200.0},
}


class TestS1171(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps({"account_name": "Harbor Supply Co", "balance": 1375.25, "commission": 200.0})
        self.assertEqual(chk.check_grade(CASE, out), [])

    def test_wrong_balance_fails(self):
        bad = json.dumps({"account_name": "Harbor Supply Co", "balance": 1575.25, "commission": 200.0})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({"account_name": "Harbor Supply Co", "balance": "1375.25", "commission": 200.0})
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
