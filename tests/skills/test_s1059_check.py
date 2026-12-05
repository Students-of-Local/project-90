import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1059" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1059_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Harbor Supply Co invoice INV-44102, gross 1,250.00, 2% discount, on time, check date 2026-03-10.",
    "expected": {
        "payee": "Harbor Supply Co",
        "payment_category": "vendor",
        "invoice_number": "INV-44102",
        "base_amount": 1250.0,
        "discount_amount": 25.0,
        "late_fee": 0.0,
        "amount_due": 1225.0,
        "check_date": "2026-03-10",
    },
}

GOOD = '{"payee": "Harbor Supply Co", "payment_category": "vendor", "invoice_number": "INV-44102", "base_amount": 1250.0, "discount_amount": 25.0, "late_fee": 0.0, "amount_due": 1225.0, "check_date": "2026-03-10"}'


class TestS1059Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_missing_key_fails(self):
        bad = GOOD.replace(', "late_fee": 0.0', '')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace('"base_amount": 1250.0', '"base_amount": "1250.0"')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_amount_fails(self):
        bad = GOOD.replace('"amount_due": 1225.0', '"amount_due": 1250.0')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_markdown_fence_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
