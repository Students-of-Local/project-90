import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / 'skills' / 's0129' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0129_' + name, SCRIPTS / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load('check')
ANS = _load('answer')

PHRASE = {
    'w2_wages': 'Form W-2', 'nec_income': 'Form 1099-NEC', 'business_pl': 'profit and loss statement',
    'rental_income': 'rental income statement', 'interest': 'Form 1099-INT', 'dividends': 'Form 1099-DIV',
    'stock_sale': 'Form 1099-B', 'retirement_dist': 'Form 1099-R', 'unemployment': 'Form 1099-G',
    'mortgage_interest': 'Form 1098 mortgage interest statement', 'property_tax': 'property tax bill',
    'charity': 'charitable donation receipt', 'childcare': 'daycare payment record',
    'tuition': 'Form 1098-T', 'equipment': 'equipment purchase invoice', 'not_reportable': 'utility bill',
}
STATUS = {'single': 'Single', 'married_joint': 'Married filing jointly',
          'head_of_household': 'Head of household', 'married_separate': 'Married filing separately'}

FACTS1 = {
    'client_name': 'Marlow Household', 'filing_status': 'single',
    'records': [
        {'source': 'Harbor Supply Co', 'doc_type': 'w2_wages', 'amount': 52300},
        {'source': 'First Prairie Bank', 'doc_type': 'interest', 'amount': 420},
        {'source': 'Tri-County Mortgage', 'doc_type': 'mortgage_interest', 'amount': 9800},
        {'source': 'Lakeview County Treasurer', 'doc_type': 'property_tax', 'amount': 3100},
        {'source': 'Greenway Utilities', 'doc_type': 'not_reportable', 'amount': 212},
        {'source': 'St. Anne Parish', 'doc_type': 'charity', 'amount': 1500},
    ],
}
FACTS2 = {
    'client_name': 'Okafor Family', 'filing_status': 'married_joint',
    'records': [
        {'source': 'Northgate Dental Group', 'doc_type': 'business_pl', 'amount': 88400},
        {'source': 'Eastside Brokerage', 'doc_type': 'stock_sale', 'amount': 6200},
        {'source': 'Pinecrest Mortgage', 'doc_type': 'mortgage_interest', 'amount': 21000},
        {'source': 'Marion County Treasurer', 'doc_type': 'property_tax', 'amount': 6800},
        {'source': 'Westside Rotary Club', 'doc_type': 'charity', 'amount': 2500},
        {'source': 'Cedar Bank', 'doc_type': 'dividends', 'amount': 1100},
        {'source': 'Union Credit Co', 'doc_type': 'interest', 'amount': 700},
    ],
}


def make_case(facts):
    lines = ['CLIENT TAX PACKET - ' + facts['client_name'], 'Filing status: ' + STATUS[facts['filing_status']],
             'Records received:']
    for i, r in enumerate(facts['records'], 1):
        lines.append(str(i) + '. ' + r['source'] + ' | ' + PHRASE[r['doc_type']] + ' | ' + format(r['amount'], ','))
    return {'input': '\n'.join(lines), 'expected': ANS.answer(facts)}


class TestS0129(unittest.TestCase):
    def setUp(self):
        self.case1 = make_case(FACTS1)
        self.case2 = make_case(FACTS2)

    def test_expected_values(self):
        e1 = self.case1['expected']
        self.assertEqual(e1['itemized_total'], 14400)
        self.assertEqual(e1['deduction_method'], 'standard')
        self.assertEqual(e1['forms_needed'], ['Form 1040'])
        e2 = self.case2['expected']
        self.assertEqual(e2['itemized_total'], 30300)
        self.assertEqual(e2['interest_dividend_total'], 1800)
        self.assertEqual(e2['forms_needed'],
                         ['Form 1040', 'Schedule A', 'Schedule B', 'Schedule C', 'Schedule D'])

    def test_valid_pass(self):
        for case in (self.case1, self.case2):
            out = json.dumps(case['expected'])
            self.assertEqual(CHECK.check_grade(case, out), [])
            self.assertEqual(CHECK.check_runtime(case['input'], out), [])

    def test_fenced_valid_pass(self):
        out = '```json\n' + json.dumps(self.case1['expected']) + '\n```'
        self.assertEqual(CHECK.check_grade(self.case1, out), [])

    def test_empty_and_junk(self):
        case = self.case2
        good = json.dumps(case['expected'])
        self.assertTrue(CHECK.check_grade(case, ''))
        self.assertTrue(CHECK.check_grade(case, good + ' extra'))
        self.assertTrue(CHECK.check_grade(case, 'Forms needed: Form 1040'))

    def test_dropped_field(self):
        case = self.case2
        for key in list(case['expected'].keys()):
            bad = copy.deepcopy(case['expected'])
            del bad[key]
            self.assertTrue(CHECK.check_grade(case, json.dumps(bad)), key)

    def test_text_field_changed(self):
        case = self.case2
        bad = copy.deepcopy(case['expected'])
        bad['records'][0]['source'] = 'x'
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(case['expected'])
        bad['records'][0]['source'] = 'Northgate Dental Grou'
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))

    def test_type_changes(self):
        case = self.case1
        bad = copy.deepcopy(case['expected'])
        bad['itemized_total'] = '14400'
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(case['expected'])
        bad['itemized_total'] = True
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(case['expected'])
        bad['itemized_total'] = 14400.0
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(case['expected'])
        bad['forms_needed'] = 'Form 1040'
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))

    def test_wrong_logic(self):
        case = self.case1
        bad = copy.deepcopy(case['expected'])
        bad['deduction_method'] = 'itemized'
        bad['forms_needed'] = ['Form 1040', 'Schedule A']
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(case['expected'])
        bad['itemized_total'] = 14399
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(case['expected'])
        bad['standard_deduction'] = 29200
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))
        case = self.case2
        bad = copy.deepcopy(case['expected'])
        bad['forms_needed'] = list(reversed(bad['forms_needed']))
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(case['expected'])
        bad['forms_needed'] = ['Form 1040', 'Schedule A', 'Schedule C', 'Schedule D']
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))
        bad = copy.deepcopy(case['expected'])
        bad['records'][1]['home_form'] = 'Schedule E'
        self.assertTrue(CHECK.check_grade(case, json.dumps(bad)))

    def test_runtime_fix_lines(self):
        case = self.case1
        bad = copy.deepcopy(case['expected'])
        bad['forms_needed'] = ['Form 1040', 'none']
        fixes = CHECK.check_runtime(case['input'], json.dumps(bad))
        self.assertTrue(fixes)
        self.assertTrue(all(f.startswith('FIX:') for f in fixes))


if __name__ == '__main__':
    unittest.main()
