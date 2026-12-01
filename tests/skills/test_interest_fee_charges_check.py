import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "interest-fee-charges" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

GOOD = '{"interest_charge": "10.00", "fees": "5.00", "service_charge": "2.00", "discount": "10.00", "principal": "1000.00", "equity": "0.00", "balance_due": "1007.00"}'
CASE = {"input": "principal 1000.00, annual rate 12, fees 5.00, service charge 2.00, discount 10.00, equity 0.00",
        "expected": {"interest_charge": "10.00", "fees": "5.00", "service_charge": "2.00", "discount": "10.00",
                     "principal": "1000.00", "equity": "0.00", "balance_due": "1007.00"}}


class InterestFeeChargesCheckTest(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_wrong_balance_fails(self):
        bad = GOOD.replace('"1007.00"', '"1017.00"')
        self.assertTrue(check.check_runtime(CASE["input"], bad))

    def test_wrong_interest_fails_grade(self):
        bad = GOOD.replace('"interest_charge": "10.00"', '"interest_charge": "12.00"')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_missing_key_fails(self):
        bad = GOOD.replace(', "equity": "0.00"', '')
        self.assertTrue(check.check_runtime(CASE["input"], bad))

    def test_extra_key_fails(self):
        bad = GOOD[:-1] + ', "note": "x"}'
        self.assertTrue(check.check_runtime(CASE["input"], bad))


if __name__ == "__main__":
    unittest.main()
