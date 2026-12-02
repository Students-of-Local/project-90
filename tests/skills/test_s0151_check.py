from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / 'skills' / 's0151' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0151_' + name, SCRIPTS / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS = {
    'units_sold': 120, 'unit_price': 24.5, 'refunds': 98.0, 'cost_per_unit': 9.75,
    'shipping_cost': 310.4, 'advertising_cost': 450.0, 'fee_percent': 2.9,
}
EXPECTED = {
    'gross_sales': 2940.0, 'refunds': 98.0, 'net_revenue': 2842.0,
    'cost_of_goods': 1170.0, 'shipping_cost': 310.4, 'advertising_cost': 450.0,
    'platform_fees': 82.42, 'total_expenses': 2012.82, 'net_profit': 829.18,
}
CASE = {'input': 'A shop sold 120 units at $24.50 ...', 'expected': EXPECTED}


class S0151Test(unittest.TestCase):
    def test_answer_matches_hand_calc(self):
        self.assertEqual(answer_mod.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check_grade(CASE, json.dumps(answer_mod.answer(FACTS))), [])

    def test_fenced_passes(self):
        out = '```json' + chr(10) + json.dumps(EXPECTED) + chr(10) + '```'
        self.assertEqual(check_grade(CASE, out), [])

    def test_int_for_whole_number_ok(self):
        d = dict(EXPECTED)
        d['gross_sales'] = 2940
        self.assertEqual(check_grade(CASE, json.dumps(d)), [])

    def test_loss_case(self):
        facts = {'units_sold': 10, 'unit_price': 15.0, 'refunds': 0.0, 'cost_per_unit': 12.0,
                 'shipping_cost': 40.0, 'advertising_cost': 60.0, 'fee_percent': 5.0}
        exp = answer_mod.answer(facts)
        self.assertEqual(exp['net_profit'], -77.5)
        self.assertEqual(check_grade({'input': 'x', 'expected': exp}, json.dumps(exp)), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ''))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + ' junk'))

    def test_missing_field_fails(self):
        d = dict(EXPECTED)
        del d['net_profit']
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_extra_field_fails(self):
        d = dict(EXPECTED)
        d['notes'] = 1
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_string_type_fails(self):
        d = dict(EXPECTED)
        d['gross_sales'] = '2940.00'
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_bool_type_fails(self):
        d = dict(EXPECTED)
        d['refunds'] = True
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_wrong_value_consistent_fails(self):
        # fee taken from gross sales, all sums consistent but wrong
        d = dict(EXPECTED)
        d['platform_fees'] = 85.26
        d['total_expenses'] = 2015.66
        d['net_profit'] = 826.34
        self.assertEqual(check_runtime(CASE['input'], json.dumps(d)), [])
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_last_digit_change_fails(self):
        d = dict(EXPECTED)
        d['net_profit'] = 829.19
        self.assertTrue(check_grade(CASE, json.dumps(d)))

    def test_inconsistent_sum_runtime_fix(self):
        d = dict(EXPECTED)
        d['total_expenses'] = 2000.0
        fixes = check_runtime(CASE['input'], json.dumps(d))
        self.assertTrue(any(f.startswith('FIX:') for f in fixes))


if __name__ == '__main__':
    unittest.main()
