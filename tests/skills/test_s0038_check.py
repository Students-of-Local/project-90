import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / 'skills' / 's0038' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0038_' + name, SCRIPTS / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')

FACTS = {
    'company': 'Harbor Supply Co',
    'ss_rate_percent': 6.2,
    'ss_wage_base': 168600,
    'medicare_rate_percent': 1.45,
    'state_rate_percent': 4,
    'withholding_table': [
        {'filing_status': 'single', 'over': 0, 'base_tax': 0, 'rate_percent': 0},
        {'filing_status': 'single', 'over': 500, 'base_tax': 0, 'rate_percent': 10},
        {'filing_status': 'single', 'over': 1500, 'base_tax': 100, 'rate_percent': 12},
        {'filing_status': 'single', 'over': 3500, 'base_tax': 340, 'rate_percent': 22},
        {'filing_status': 'married', 'over': 0, 'base_tax': 0, 'rate_percent': 0},
        {'filing_status': 'married', 'over': 1000, 'base_tax': 0, 'rate_percent': 10},
        {'filing_status': 'married', 'over': 3000, 'base_tax': 200, 'rate_percent': 12},
        {'filing_status': 'married', 'over': 7000, 'base_tax': 680, 'rate_percent': 22},
    ],
    'employees': [
        {'name': 'Dana Ortiz', 'filing_status': 'single', 'gross_pay': 2000, 'retirement_percent': 5,
         'health_premium': 100, 'ytd_ss_wages': 10000, 'garnishment': 0},
        {'name': 'Priya Nair', 'filing_status': 'married', 'gross_pay': 6000, 'retirement_percent': 10,
         'health_premium': 200, 'ytd_ss_wages': 166000, 'garnishment': 150},
    ],
}

INPUT = (
    'Harbor Supply Co - Payroll Register, biweekly\n'
    'Rates: Social Security 6.2% to wage base 168,600; Medicare 1.45%; State 4%\n'
    'Single table: over 0 base 0 0% | over 500 base 0 10% | over 1,500 base 100 12% | over 3,500 base 340 22%\n'
    'Married table: over 0 base 0 0% | over 1,000 base 0 10% | over 3,000 base 200 12% | over 7,000 base 680 22%\n'
    'Dana Ortiz | Single | gross 2,000.00 | 401k 5% | health 100.00 | YTD SS wages 10,000.00 | garnish 0.00\n'
    'Priya Nair | Married | gross 6,000.00 | 401k 10% | health 200.00 | YTD SS wages 166,000.00 | garnish 150.00\n'
)


class S0038CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}

    def bad(self, mutate):
        obj = copy.deepcopy(self.expected)
        mutate(obj)
        return json.dumps(obj)

    def test_known_values(self):
        e = self.expected
        self.assertEqual(e['employees'][0]['federal_tax'], 136.0)
        self.assertEqual(e['employees'][0]['net_pay'], 1446.65)
        self.assertEqual(e['employees'][1]['social_security'], 161.2)
        self.assertEqual(e['employees'][1]['ss_limit'], 'capped')
        self.assertEqual(e['totals']['federal_deposit'], 1381.3)
        self.assertEqual(e['totals']['total_net_pay'], 5579.35)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.expected)), [])

    def test_empty_and_junk(self):
        self.assertTrue(check.check_grade(self.case, ''))
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + ' x'))
        self.assertTrue(check.check_grade(self.case, '```json\n' + json.dumps(self.expected) + '\n```'))

    def test_dropped_field(self):
        def m(o):
            del o['employees'][0]['medicare']
        self.assertTrue(check.check_grade(self.case, self.bad(m)))

        def m2(o):
            del o['totals']
        self.assertTrue(check.check_grade(self.case, self.bad(m2)))

    def test_text_wrong(self):
        def m(o):
            o['company'] = 'x'
        self.assertTrue(check.check_grade(self.case, self.bad(m)))

        def m2(o):
            o['employees'][0]['name'] = 'dana ortiz'
        self.assertTrue(check.check_grade(self.case, self.bad(m2)))

    def test_type_wrong(self):
        def m(o):
            o['employees'][0]['net_pay'] = str(o['employees'][0]['net_pay'])
        self.assertTrue(check.check_grade(self.case, self.bad(m)))

        def m2(o):
            o['employees'][1]['ss_wages'] = True
        self.assertTrue(check.check_grade(self.case, self.bad(m2)))

    def test_wrong_numbers(self):
        def m(o):
            o['employees'][0]['federal_tax'] += 0.01
        self.assertTrue(check.check_grade(self.case, self.bad(m)))

        def m2(o):
            o['totals']['federal_deposit'] -= 0.01
        self.assertTrue(check.check_grade(self.case, self.bad(m2)))

    def test_consistent_but_wrong(self):
        # uses 401k to reduce FICA wages: internally consistent, wrong against the key
        def m(o):
            e = o['employees'][0]
            e['social_security'] = 112.8
            e['medicare'] = 26.38
            e['total_deductions'] = round(e['total_deductions'] - 5.0 - 1.17, 2)
            e['net_pay'] = round(e['gross_pay'] - e['total_deductions'], 2)
        self.assertTrue(check.check_grade(self.case, self.bad(m)))

    def test_runtime_catches_inconsistency(self):
        def m(o):
            o['employees'][0]['net_pay'] = 1000.0
        self.assertTrue(check.check_runtime(INPUT, self.bad(m)))

        def m2(o):
            o['employees'][1]['ss_limit'] = 'not_capped'
        self.assertTrue(check.check_runtime(INPUT, self.bad(m2)))


if __name__ == '__main__':
    unittest.main()
