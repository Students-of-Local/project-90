import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0038' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0038_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'company': 'Harbor Supply Co',
    'social_security_rate': 6.2,
    'social_security_wage_base': 168600,
    'medicare_rate': 1.45,
    'state_tax_rate': 3,
    'wage_table': [
        {'at_least': 0, 'less_than': 400, 'single': 0, 'married': 0},
        {'at_least': 400, 'less_than': 600, 'single': 20, 'married': 10},
        {'at_least': 600, 'less_than': 800, 'single': 42, 'married': 24},
        {'at_least': 800, 'less_than': 1000, 'single': 66, 'married': 42},
        {'at_least': 1000, 'less_than': 1200, 'single': 92, 'married': 62},
        {'at_least': 1200, 'less_than': 1500, 'single': 126, 'married': 90},
        {'at_least': 1500, 'less_than': 2000, 'single': 180, 'married': 138},
        {'at_least': 2000, 'less_than': 3000, 'single': 270, 'married': 220},
    ],
    'employees': [
        {'name': 'Dana Whitfield', 'filing_status': 'single', 'gross_pay': 1450.0,
         'retirement_percent': 5, 'health_premium': 62.5,
         'ytd_social_security_wages': 38000.0, 'union_dues': 12.0, 'garnishment': 0.0},
        {'name': 'Luis Okafor', 'filing_status': 'married', 'gross_pay': 2400.0,
         'retirement_percent': 10, 'health_premium': 120.0,
         'ytd_social_security_wages': 168000.0, 'union_dues': 0.0, 'garnishment': 150.0},
    ],
}

INPUT = ('PAYROLL REGISTER - Harbor Supply Co - Weekly\n'
         'Dana Whitfield | Single | Gross 1,450.00\n'
         'Luis Okafor | Married | Gross 2,400.00\n')


class PayrollCheckTest(unittest.TestCase):
    def setUp(self):
        self.good = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.good}

    def run_grade(self, obj):
        text = obj if isinstance(obj, str) else json.dumps(obj)
        return check.check_grade(self.case, text)

    def mutated(self):
        return json.loads(json.dumps(self.good))

    def test_known_values(self):
        e = self.good['employees']
        self.assertEqual(e[0]['social_security_tax'], 86.03)
        self.assertEqual(e[0]['net_pay'], 1031.4)
        self.assertEqual(e[1]['ss_status'], 'partial')
        self.assertEqual(e[1]['net_pay'], 1538.54)
        self.assertEqual(self.good['totals']['federal_deposit_due'], 698.82)

    def test_valid_passes(self):
        self.assertEqual(self.run_grade(self.good), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.good)), [])

    def test_empty_fails(self):
        self.assertTrue(self.run_grade(''))

    def test_junk_appended_fails(self):
        self.assertTrue(self.run_grade(json.dumps(self.good) + ' extra'))

    def test_fence_fails(self):
        self.assertTrue(self.run_grade('```json\n' + json.dumps(self.good) + '\n```'))

    def test_dropped_field_fails(self):
        bad = self.mutated()
        del bad['totals']
        self.assertTrue(self.run_grade(bad))
        bad = self.mutated()
        del bad['employees'][0]['medicare_tax']
        self.assertTrue(self.run_grade(bad))

    def test_first_text_field_x_fails(self):
        bad = self.mutated()
        bad['company'] = 'x'
        self.assertTrue(self.run_grade(bad))
        bad = self.mutated()
        bad['employees'][0]['name'] = 'x'
        self.assertTrue(self.run_grade(bad))

    def test_wrong_type_fails(self):
        bad = self.mutated()
        bad['employees'][0]['net_pay'] = '1031.40'
        self.assertTrue(self.run_grade(bad))
        bad = self.mutated()
        bad['employees'] = {}
        self.assertTrue(self.run_grade(bad))

    def test_small_number_change_fails(self):
        bad = self.mutated()
        bad['employees'][1]['social_security_tax'] = 37.21
        self.assertTrue(self.run_grade(bad))

    def test_consistent_but_wrong_fails(self):
        # self-consistent figures that differ from the key (wrong bracket)
        bad = self.mutated()
        e = bad['employees'][0]
        e['federal_income_tax'] = 92.0
        e['total_deductions'] = round(e['total_deductions'] - 34.0, 2)
        e['net_pay'] = round(e['net_pay'] + 34.0, 2)
        bad['totals']['federal_income_tax'] = round(bad['totals']['federal_income_tax'] - 34.0, 2)
        bad['totals']['net_pay'] = round(bad['totals']['net_pay'] + 34.0, 2)
        bad['totals']['federal_deposit_due'] = round(bad['totals']['federal_deposit_due'] - 34.0, 2)
        self.assertEqual(check.check_runtime(INPUT, json.dumps(bad)), [])
        self.assertTrue(self.run_grade(bad))

    def test_bad_enum_fails(self):
        bad = self.mutated()
        bad['employees'][0]['ss_status'] = 'within'
        self.assertTrue(self.run_grade(bad))

    def test_arithmetic_inconsistency_fix(self):
        bad = self.mutated()
        bad['totals']['gross_pay'] = 1.0
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_capped_employee_status_none(self):
        facts = json.loads(json.dumps(FACTS))
        facts['employees'][0]['ytd_social_security_wages'] = 170000.0
        out = ans.answer(facts)
        self.assertEqual(out['employees'][0]['ss_status'], 'none')
        self.assertEqual(out['employees'][0]['social_security_tax'], 0.0)


if __name__ == '__main__':
    unittest.main()
