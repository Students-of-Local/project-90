import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1273" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1273_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

EXPECTED = {
    "employer_name": "Harbor Supply Co",
    "quarter": "Q2",
    "total_gross_wages": 13500,
    "taxable_wages": 13500,
    "employee_tax_withheld": 1350,
    "employer_tax_due": 1674,
    "total_tax_due": 3024,
    "deposit_required": "yes",
}
CASE = {"input": "", "expected": EXPECTED}

GOOD = '{"employer_name": "Harbor Supply Co", "quarter": "Q2", "total_gross_wages": 13500, "taxable_wages": 13500, "employee_tax_withheld": 1350, "employer_tax_due": 1674, "total_tax_due": 3024, "deposit_required": "yes"}'


class TestS1273(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_employer_fails(self):
        bad = GOOD.replace("Harbor Supply Co", "harbor supply co")
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_number_fails(self):
        bad = GOOD.replace("3024", "3025")
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace("1350", "\"1350\"")
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
