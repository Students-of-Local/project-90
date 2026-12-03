import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'skills' / 's0129' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'taxpayer': 'Dana Whitfield',
    'filing_status': 'single',
    'records': [
        {'source': 'Harbor Supply Co', 'doc_type': 'w2_wages', 'amount': 52400.0},
        {'source': 'Lakeview Credit Union', 'doc_type': 'interest_income', 'amount': 210.55},
        {'source': 'Northgate Funds', 'doc_type': 'dividend_income', 'amount': 1420.0},
        {'source': 'Pine Street Design', 'doc_type': 'nec_income', 'amount': 3800.0},
        {'source': 'Brightline Software', 'doc_type': 'business_expense', 'amount': 650.0},
        {'source': 'Calder Bank', 'doc_type': 'mortgage_interest', 'amount': 6200.0},
        {'source': 'Eastfield College', 'doc_type': 'tuition', 'amount': 4000.0},
    ],
}
TEXT = 'Organizer for Dana Whitfield, Single. ' + ' | '.join(r['source'] for r in FACTS['records'])


def make_case(facts=FACTS, text=TEXT):
    return {'input': text, 'expected': ans.answer(facts)}


class S0129Test(unittest.TestCase):
    def test_valid(self):
        case = make_case()
        out = json.dumps(case['expected'])
        self.assertEqual(check.check_grade(case, out), [])
        self.assertEqual(check.check_runtime(case['input'], out), [])

    def test_expected_values(self):
        e = ans.answer(FACTS)
        self.assertEqual(e['deduction_method'], 'standard')
        self.assertEqual(e['forms_needed'], ['Form 1040', 'Schedule 1', 'Schedule B', 'Schedule C', 'Schedule SE', 'Form 8863'])
        self.assertAlmostEqual(e['interest_dividend_total'], 1630.55)

    def test_itemized_case(self):
        facts = {
            'taxpayer': 'Omar Reyes', 'filing_status': 'head_of_household',
            'records': [
                {'source': 'Calder Bank', 'doc_type': 'mortgage_interest', 'amount': 14300.0},
                {'source': 'Marlow County', 'doc_type': 'property_tax', 'amount': 11800.0},
                {'source': 'Summit Brokerage', 'doc_type': 'stock_sale', 'amount': 9000.0},
            ],
        }
        e = ans.answer(facts)
        self.assertEqual(e['deduction_method'], 'itemized')
        self.assertEqual(e['forms_needed'], ['Form 1040', 'Schedule A', 'Schedule D', 'Form 8949'])
        case = {'input': 'Omar Reyes Calder Bank Marlow County Summit Brokerage', 'expected': e}
        self.assertEqual(check.check_grade(case, json.dumps(e)), [])

    def test_bad_outputs(self):
        case = make_case()
        good = case['expected']
        self.assertTrue(check.check_grade(case, ''))
        self.assertTrue(check.check_grade(case, json.dumps(good) + ' junk'))
        d = json.loads(json.dumps(good))
        del d['forms_needed']
        self.assertTrue(check.check_grade(case, json.dumps(d)))
        d = json.loads(json.dumps(good))
        d['taxpayer'] = 'x'
        self.assertTrue(check.check_grade(case, json.dumps(d)))
        d = json.loads(json.dumps(good))
        d['itemized_total'] = '10200'
        self.assertTrue(check.check_grade(case, json.dumps(d)))
        d = json.loads(json.dumps(good))
        d['interest_dividend_total'] = 1630.51
        self.assertTrue(check.check_grade(case, json.dumps(d)))
        d = json.loads(json.dumps(good))
        d['record_forms'][0]['form'] = 'Schedule C'
        self.assertTrue(check.check_grade(case, json.dumps(d)))
        d = json.loads(json.dumps(good))
        d['forms_needed'] = list(reversed(d['forms_needed']))
        self.assertTrue(check.check_grade(case, json.dumps(d)))
        d = json.loads(json.dumps(good))
        d['deduction_method'] = 'itemized'
        self.assertTrue(check.check_grade(case, json.dumps(d)))

    def test_tie_is_standard(self):
        facts = {
            'taxpayer': 'Lena Okoye', 'filing_status': 'single',
            'records': [{'source': 'Calder Bank', 'doc_type': 'mortgage_interest', 'amount': 14600.0},
                        {'source': 'Northgate Funds', 'doc_type': 'dividend_income', 'amount': 1500.0}],
        }
        e = ans.answer(facts)
        self.assertEqual(e['deduction_method'], 'standard')
        self.assertEqual(e['forms_needed'], ['Form 1040'])


if __name__ == '__main__':
    unittest.main()
