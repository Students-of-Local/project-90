import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's1273' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('check_s1273', _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)


GOOD = ('{"employer": "Harbor Supply Co", "period_end": "2026-03-31", "filing_due": "2026-04-30", '
        '"total_wages": 3000, "taxable_ss_wages": 2000, "taxable_medicare_wages": 2000, '
        '"taxable_fui_wages": 2000, "employee_fica_tax": 152, "employer_fica_tax": 152, '
        '"fui_tax": 12, "federal_withholding_total": 250, "total_liability": 566, '
        '"total_deposits": 1200, "balance_due": 0, "overpayment": 634, "filing_status": "overpaid"}')

CASE = {'input': {}, 'expected': {
    'employer': 'Harbor Supply Co', 'period_end': '2026-03-31', 'filing_due': '2026-04-30',
    'total_wages': 3000, 'taxable_ss_wages': 2000, 'taxable_medicare_wages': 2000,
    'taxable_fui_wages': 2000, 'employee_fica_tax': 152, 'employer_fica_tax': 152,
    'fui_tax': 12, 'federal_withholding_total': 250, 'total_liability': 566,
    'total_deposits': 1200, 'balance_due': 0, 'overpayment': 634, 'filing_status': 'overpaid'}}


class TestS1273(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_liability_fails(self):
        bad = GOOD.replace('"total_liability": 566', '"total_liability": 565')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace('"fui_tax": 12', '"fui_tax": "12"')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_status_fails(self):
        bad = GOOD.replace('"overpaid"', '"settled"')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ''))


if __name__ == '__main__':
    unittest.main()
