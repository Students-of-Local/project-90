import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1059" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1059_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Harbor Supply Co ...",
    "expected": {"payee": "Harbor Supply Co", "amount": 1130.49, "memo": "Acct 4471 water", "due_date": "2026-03-14"},
}


class TestS1059Check(unittest.TestCase):
    def test_valid_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, good), [])

    def test_wrong_amount_fails(self):
        bad = json.dumps({**CASE["expected"], "amount": 1130.5})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_string_amount_fails(self):
        bad = json.dumps({**CASE["expected"], "amount": "1130.49"})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_payee_case_fails(self):
        bad = json.dumps({**CASE["expected"], "payee": "harbor supply co"})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
