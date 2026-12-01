import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0151" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0151_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Harbor Lane Goods sold 3 units at 20.00 and 2 at 15.50. Refunds 10.00. Expenses 5.00 and 7.25.",
    "expected": {
        "merchant": "Harbor Lane Goods",
        "gross_sales": 91.0,
        "refunds": 10.0,
        "net_revenue": 81.0,
        "total_expenses": 12.25,
    },
}

GOOD = '{"merchant": "Harbor Lane Goods", "gross_sales": 91.00, "refunds": 10.00, "net_revenue": 81.00, "total_expenses": 12.25}'


class TestS0151Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_net_fails(self):
        bad = GOOD.replace("81.00", "91.00")
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace("91.00", '"91.00"')
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = GOOD[:-1] + ', "note": "x"}'
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
