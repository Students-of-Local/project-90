import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0038' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load('check')
ANS = _load('answer')

BASE = {
    'employee': 'Maria Quist', 'filing_status': 'single', 'regular_hours': 40,
    'overtime_hours': 5, 'hourly_rate': 20.0, 'retirement_percent': 5,
    'health_premium': 60.0, 'ytd_ss_wages': 50000.0, 'ss_wage_base': 168600.0,
    'ss_rate_percent': 6.2, 'medicare_rate_percent': 1.45,
    'allowance_single': 150.0, 'allowance_married': 300.0, 'bracket_limit': 600.0,
    'rate_low_percent': 10, 'rate_high_percent': 20, 'union_dues': 12.5,
    'garnishment': 25.0,
}


def make_case(facts):
    text = ('Harbor Supply Co Payroll Register. Employee: ' + facts['employee']
            + ' Status: ' + facts['filing_status'])
    return {'input': text, 'expected': ANS.answer(facts)}


class PayrollCheck(unittest.TestCase):
    def test_known_values(self):
        a = ANS.answer(BASE)
        self.assertEqual(a['gross_pay'], 950.0)
        self.assertEqual(a['federal_tax'], 78.5)
        self.assertEqual(a['social_security'], 55.18)
        self.assertEqual(a['medicare'], 12.91)
        self.assertEqual(a['net_pay'], 658.41)
        self.assertEqual(a['tax_deposit_due'], 214.68)
        self.assertEqual(a['ss_status'], 'full')

    def test_valid_pass(self):
        for facts in (BASE, dict(BASE, filing_status='married', ytd_ss_wages=168500.0),
                      dict(BASE, ytd_ss_wages=170000.0)):
            case = make_case(facts)
            self.assertEqual(CHECK.check_grade(case, json.dumps(case['expected'])), [])

    def test_statuses(self):
        self.assertEqual(ANS.answer(dict(BASE, ytd_ss_wages=168500.0))['ss_status'], 'partial')
        self.assertEqual(ANS.answer(dict(BASE, ytd_ss_wages=170000.0))['ss_status'], 'capped')

    def test_bad_outputs(self):
        case = make_case(BASE)
        good = dict(case['expected'])
        bads = []
        d = dict(good)
        del d['net_pay']
        bads.append(json.dumps(d))
        bads.append(json.dumps(dict(good, employee='x')))
        bads.append(json.dumps(dict(good, net_pay='658.41')))
        bads.append(json.dumps(dict(good, net_pay=658.42)))
        bads.append(json.dumps(dict(good, federal_tax=78.51)))
        bads.append(json.dumps(dict(good, ss_status='partial')))
        bads.append(json.dumps(good) + ' extra')
        bads.append(json.dumps(dict(good, extra=1)))
        bads.append('')
        for b in bads:
            self.assertTrue(CHECK.check_grade(case, b), b)


if __name__ == '__main__':
    unittest.main()
