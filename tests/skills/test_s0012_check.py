import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'skills' / 's0012' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0012_' + name, BASE / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load('check')
ANS = _load('answer')

FACTS = {
    'restaurant': 'Cedar Hollow Bistro',
    'approvers': ['M. Okafor', 'L. Brandt'],
    'budget_lines': [
        {'category': 'food', 'budget': 12000},
        {'category': 'beverage', 'budget': 3500},
        {'category': 'supplies', 'budget': 1800},
        {'category': 'utilities', 'budget': 2400},
    ],
    'payroll_budget': 2000,
    'payroll': [
        {'employee': 'Ana Duarte', 'hours': 38.5, 'rate': 18.0, 'timesheet': 'signed'},
        {'employee': 'Tom Weller', 'hours': 40, 'rate': 21.5, 'timesheet': 'unsigned'},
        {'employee': 'Ivy Chen', 'hours': 32, 'rate': 17.25, 'timesheet': 'signed'},
    ],
    'transactions': [
        {'ref': 'INV-2041', 'vendor': 'Harbor Supply Co', 'category': 'food', 'amount': 4250.0, 'approved_by': 'M. Okafor'},
        {'ref': 'INV-2042', 'vendor': 'Lakeside Produce', 'category': 'food', 'amount': 5100.5, 'approved_by': 'L. Brandt'},
        {'ref': 'INV-2043', 'vendor': 'Northgate Print', 'category': 'marketing', 'amount': 600.0, 'approved_by': 'M. Okafor'},
        {'ref': 'INV-2044', 'vendor': 'Lakeside Produce', 'category': 'food', 'amount': 3100.0, 'approved_by': 'M. Okafor'},
        {'ref': 'INV-2045', 'vendor': 'Delta Beverage', 'category': 'beverage', 'amount': 1900.0, 'approved_by': 'none'},
        {'ref': 'INV-2046', 'vendor': 'Pine Paper Co', 'category': 'supplies', 'amount': 950.0, 'approved_by': 'T. Weller'},
    ],
}

TEXT = '\n'.join([
    'Cedar Hollow Bistro - Cost Control Packet',
    'Authorized approvers: M. Okafor, L. Brandt',
    'BUDGET (USD): Food 12,000 | Beverage 3,500 | Supplies 1,800 | Utilities 2,400',
    'Payroll budget: 2,000',
    'PAYROLL: Ana Duarte, 38.5 h, 18.00, signed | Tom Weller, 40 h, 21.50, unsigned | Ivy Chen, 32 h, 17.25, signed',
    'INV-2041 | Harbor Supply Co | Food | 4,250.00 | M. Okafor',
    'INV-2042 | Lakeside Produce | Food | 5,100.50 | L. Brandt',
    'INV-2043 | Northgate Print | Marketing | 600.00 | M. Okafor',
    'INV-2044 | Lakeside Produce | Food | 3,100.00 | M. Okafor',
    'INV-2045 | Delta Beverage | Beverage | 1,900.00 | none',
    'INV-2046 | Pine Paper Co | Supplies | 950.00 | T. Weller',
])

EXPECTED = ANS.answer(FACTS)
CASE = {'input': TEXT, 'expected': EXPECTED}


class S0012Test(unittest.TestCase):
    def test_answer_values(self):
        decs = [t['decision'] for t in EXPECTED['transactions']]
        self.assertEqual(decs, ['ok', 'ok', 'no_budget_line', 'over_budget', 'not_authorized', 'not_authorized'])
        self.assertAlmostEqual(EXPECTED['categories'][0]['spent'], 12450.5)
        self.assertEqual(EXPECTED['categories'][0]['status'], 'over_budget')
        self.assertAlmostEqual(EXPECTED['payroll_total'], 2105.0)
        self.assertEqual(EXPECTED['payroll_status'], 'over_budget')
        self.assertEqual([p['decision'] for p in EXPECTED['payroll']], ['ok', 'unsigned_timesheet', 'ok'])

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(CHECK.check_runtime(TEXT, json.dumps(EXPECTED)), [])

    def test_int_for_whole_number_passes(self):
        out = copy.deepcopy(EXPECTED)
        out['payroll_total'] = 2105
        self.assertEqual(CHECK.check_grade(CASE, json.dumps(out)), [])

    def test_dropped_field_fails(self):
        out = copy.deepcopy(EXPECTED)
        del out['payroll_total']
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(out)))

    def test_first_text_field_x_fails(self):
        out = copy.deepcopy(EXPECTED)
        out['restaurant'] = 'x'
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(out)))

    def test_type_change_fails(self):
        out = copy.deepcopy(EXPECTED)
        out['payroll_total'] = '2105.0'
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(out)))
        out = copy.deepcopy(EXPECTED)
        out['categories'][0]['spent'] = True
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(out)))

    def test_wrong_decision_fails(self):
        out = copy.deepcopy(EXPECTED)
        out['transactions'][3]['decision'] = 'ok'
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(out)))

    def test_one_digit_change_fails(self):
        out = copy.deepcopy(EXPECTED)
        out['categories'][0]['spent'] = 12450.51
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(out)))

    def test_reordered_rows_fail(self):
        out = copy.deepcopy(EXPECTED)
        out['transactions'].reverse()
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(out)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(EXPECTED) + ' extra'))
        self.assertTrue(CHECK.check_grade(CASE, ''))
        self.assertTrue(CHECK.check_grade(CASE, '```json\n' + json.dumps(EXPECTED) + '\n```'))

    def test_messages_do_not_leak_expected(self):
        out = copy.deepcopy(EXPECTED)
        out['transactions'][3]['decision'] = 'ok'
        out['payroll_total'] = 1.0
        lines = CHECK.check_grade(CASE, json.dumps(out))
        self.assertTrue(lines)
        joined = ' '.join(lines)
        for word in ['over_budget', 'not_authorized', '2105', '12450']:
            self.assertNotIn(word, joined)


if __name__ == '__main__':
    unittest.main()
