import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0151' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'store_name': 'Juniper Lane Goods',
    'period': 'March 2025',
    'orders': [
        {'order_id': 'A-1001', 'quantity': 2, 'unit_price': 12.5, 'status': 'shipped'},
        {'order_id': 'A-1002', 'quantity': 1, 'unit_price': 40.0, 'status': 'refunded'},
        {'order_id': 'A-1003', 'quantity': 3, 'unit_price': 9.0, 'status': 'cancelled'},
        {'order_id': 'A-1004', 'quantity': 4, 'unit_price': 5.25, 'status': 'shipped'},
    ],
    'marketplace_fee_percent': 10.0,
    'expenses': [
        {'category': 'advertising', 'amount': 30.0},
        {'category': 'shipping_supplies', 'amount': 18.4},
        {'category': 'owner_draw', 'amount': 100.0},
        {'category': 'software', 'amount': 12.0},
    ],
}


class TestS0151(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': 'report text', 'expected': self.expected}

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e['gross_sales'], 86.0)
        self.assertEqual(e['refunds'], 40.0)
        self.assertEqual(e['net_revenue'], 46.0)
        self.assertEqual(e['marketplace_fees'], 4.6)
        self.assertEqual(e['other_expenses'], 60.4)
        self.assertEqual(e['total_expenses'], 65.0)
        self.assertEqual(e['net_profit'], -19.0)
        self.assertEqual(e['units_sold'], 6)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        self.assertEqual(check.check_runtime('x', json.dumps(self.expected)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_missing_field_fails(self):
        bad = dict(self.expected)
        del bad['refunds']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = dict(self.expected)
        bad['marketplace_fees'] = 4.61
        bad['total_expenses'] = 65.01
        bad['net_profit'] = -19.01
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(self.expected)
        bad['units_sold'] = '6'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = dict(self.expected)
        bad['units_sold'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = dict(self.expected)
        bad['gross_sales'] = '86.00'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_junk_and_fence_fail(self):
        good = json.dumps(self.expected)
        self.assertTrue(check.check_grade(self.case, good + ' junk'))
        self.assertTrue(check.check_grade(self.case, '```json\n' + good + '\n```'))

    def test_extra_key_fails(self):
        bad = dict(self.expected)
        bad['note'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_fails_runtime(self):
        bad = dict(self.expected)
        bad['net_profit'] = 10.0
        self.assertTrue(check.check_runtime('x', json.dumps(bad)))

    def test_owner_draw_counted_fails(self):
        bad = dict(self.expected)
        bad['other_expenses'] = 160.4
        bad['total_expenses'] = 165.0
        bad['net_profit'] = -119.0
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
