import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0124' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'taxpayer': 'Harbor Supply Co',
    'entity_type': 'c_corporation',
    'avg_gross_receipts': 41250000,
    'method_elected': 'cash',
    'lines': [
        {'description': 'Customer invoices', 'item_type': 'sales_revenue', 'treatment': 'recognized_when_received', 'amount': 180000},
        {'description': 'Dock lease payment', 'item_type': 'operating_expense', 'treatment': 'deducted_when_paid', 'amount': 4200},
        {'description': 'Forklift', 'item_type': 'equipment_purchase', 'treatment': 'expensed_immediately', 'amount': 18500},
    ],
}
INPUT = (
    'Taxpayer: Harbor Supply Co\nEntity: C corporation\n'
    'Average annual gross receipts, prior 3 years: $41,250,000\nMethod on file: cash method\n'
    '1. Customer invoices | revenue | recognized when received | $180,000\n'
    '2. Dock lease payment | operating expense | deducted when paid | $4,200\n'
    '3. Forklift | equipment purchase | expensed immediately | $18,500\n'
)

FACTS2 = {
    'taxpayer': 'Pine Ridge Bakery',
    'entity_type': 'sole_proprietor',
    'avg_gross_receipts': 920000,
    'method_elected': 'accrual',
    'lines': [
        {'description': 'Wholesale orders', 'item_type': 'sales_revenue', 'treatment': 'recognized_when_received', 'amount': 64000},
        {'description': 'Label printer', 'item_type': 'equipment_purchase', 'treatment': 'expensed_immediately', 'amount': 2500},
        {'description': 'Past-due cafe account', 'item_type': 'bad_debt', 'treatment': 'reserve_method', 'amount': 1300},
    ],
}
INPUT2 = (
    'Taxpayer: Pine Ridge Bakery\nsole proprietor\nReceipts $920,000\naccrual basis\n'
    'Wholesale orders | sales revenue | recognized at collection | $64,000\n'
    'Label printer | fixed asset purchase | fully expensed in year of purchase | $2,500\n'
    'Past-due cafe account | bad debt | allowance for doubtful accounts | $1,300\n'
)


def make_case(facts, text):
    return {'input': text, 'facts': facts, 'expected': ans.answer(facts)}


class TestS0124(unittest.TestCase):
    def setUp(self):
        self.case = make_case(FACTS, INPUT)
        self.case2 = make_case(FACTS2, INPUT2)

    def test_expected_values(self):
        e = self.case['expected']
        self.assertEqual(e['method_permitted'], 'not_permitted')
        self.assertEqual(e['conclusion'], 'change_method')
        self.assertEqual(e['exception_count'], 1)
        e2 = self.case2['expected']
        self.assertEqual(e2['method_permitted'], 'permitted')
        self.assertEqual(e2['exception_count'], 2)
        self.assertEqual(e2['entries'][1]['decision'], 'compliant')
        self.assertEqual(e2['conclusion'], 'adjust_entries')

    def test_valid_pass(self):
        for c in (self.case, self.case2):
            out = json.dumps(c['expected'], indent=2)
            self.assertEqual(check.check_grade(c, out), [])
            self.assertEqual(check.check_runtime(c['input'], out), [])

    def test_empty_and_junk(self):
        out = json.dumps(self.case['expected'])
        self.assertTrue(check.check_grade(self.case, ''))
        self.assertTrue(check.check_grade(self.case, out + ' done'))
        self.assertTrue(check.check_grade(self.case, '```json\n' + out + '\n```'))

    def test_wrong_fields(self):
        base = self.case['expected']
        muts = []
        m = copy.deepcopy(base); m['taxpayer'] = 'x'; muts.append(m)
        m = copy.deepcopy(base); del m['conclusion']; muts.append(m)
        m = copy.deepcopy(base); m['exception_count'] = '1'; muts.append(m)
        m = copy.deepcopy(base); m['method_permitted'] = 'permitted'; muts.append(m)
        m = copy.deepcopy(base); m['entries'][0]['decision'] = 'exception'; muts.append(m)
        m = copy.deepcopy(base); m['entries'][2]['decision'] = 'compliant'; muts.append(m)
        m = copy.deepcopy(base); m['entries'][1]['description'] = 'Dock lease paymen'; muts.append(m)
        m = copy.deepcopy(base); m['entries'].reverse(); muts.append(m)
        m = copy.deepcopy(base); m['extra'] = 1; muts.append(m)
        for bad in muts:
            self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_equipment_boundary_amount_graded(self):
        bad = copy.deepcopy(self.case2['expected'])
        bad['entries'][1]['decision'] = 'exception'
        bad['exception_count'] = 3
        self.assertTrue(check.check_grade(self.case2, json.dumps(bad)))

    def test_runtime_messages_do_not_leak(self):
        bad = copy.deepcopy(self.case['expected'])
        bad['exception_count'] = 2
        fixes = check.check_runtime(self.case['input'], json.dumps(bad))
        self.assertTrue(fixes)
        for f in fixes:
            self.assertNotIn('change_method', f)


if __name__ == '__main__':
    unittest.main()
