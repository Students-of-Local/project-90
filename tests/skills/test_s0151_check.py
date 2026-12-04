import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'skills' / 's0151' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0151_' + name, BASE / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'orders': [
        {'order_id': 'HS-1041', 'quantity': 2, 'unit_price': 24.5, 'discount_percent': 10, 'status': 'shipped'},
        {'order_id': 'HS-1042', 'quantity': 1, 'unit_price': 80.0, 'discount_percent': 0, 'status': 'refunded'},
        {'order_id': 'HS-1043', 'quantity': 3, 'unit_price': 12.0, 'discount_percent': 0, 'status': 'cancelled'},
        {'order_id': 'HS-1044', 'quantity': 4, 'unit_price': 9.99, 'discount_percent': 5, 'status': 'shipped'},
    ],
    'processing_fee_percent': 3,
    'expenses': [
        {'category': 'advertising', 'amount': 120.0},
        {'category': 'shipping', 'amount': 64.3},
        {'category': 'inventory', 'amount': 310.0},
        {'category': 'platform_fees', 'amount': 39.0},
    ],
}

TEXT = '''Harbor Supply Co - order export, March
Order | Qty | Unit price | Discount | Status
HS-1041 | 2 | $24.50 | 10% | shipped
HS-1042 | 1 | $80.00 | 0% | refunded
HS-1043 | 3 | $12.00 | 0% | cancelled
HS-1044 | 4 | $9.99 | 5% | shipped
Payment processor fee: 3% of gross sales.
Meta ads | $120.00
USPS shipping labels | $64.30
Wholesale stock | $310.00
Store plan (platform fee) | $39.00
'''


class S0151Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': TEXT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        self.assertAlmostEqual(self.expected['gross_sales'], 162.06)
        self.assertAlmostEqual(self.expected['total_expenses'], 538.16)
        self.assertAlmostEqual(self.expected['net_profit'], -456.10)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(TEXT, self.good), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, '```json\n' + self.good + '\n```'), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' junk'))

    def test_dropped_field(self):
        bad = dict(self.expected)
        del bad['refunds']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_field_changed(self):
        bad = json.loads(self.good)
        bad['orders'][0]['order_id'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type(self):
        bad = json.loads(self.good)
        bad['gross_sales'] = str(bad['gross_sales'])
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_small_number_change(self):
        bad = json.loads(self.good)
        bad['orders'][3]['line_total'] = 37.95
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_cancelled_counted_fails(self):
        bad = json.loads(self.good)
        bad['gross_sales'] += 36.0
        bad['net_revenue'] += 36.0
        bad['net_profit'] += 36.0
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_runtime(self):
        bad = json.loads(self.good)
        bad['net_profit'] = 0.0
        self.assertTrue(check.check_runtime(TEXT, json.dumps(bad)))

    def test_wrong_fee_runtime(self):
        bad = json.loads(self.good)
        bad['expenses_by_category'][5]['total'] = 5.86
        bad['total_expenses'] += 1.0
        bad['net_profit'] -= 1.0
        self.assertTrue(check.check_runtime(TEXT, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
