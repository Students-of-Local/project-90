import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0882' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')

FACTS = [
    {'applicant_name': 'Dana Whitfield', 'form_serial': 'WL-004821', 'application_date': '2025-07-14',
     'age_years': 34, 'residence_months': 48, 'license_kind': 'fishing', 'term': 'annual',
     'hunter_ed_card': 'no', 'revocation_status': 'clear', 'amount_tendered': 30.0},
    {'applicant_name': 'Priya Nandakumar', 'form_serial': 'WL-004822', 'application_date': '2026-02-27',
     'age_years': 71, 'residence_months': 240, 'license_kind': 'small_game', 'term': 'three_day',
     'hunter_ed_card': 'no', 'revocation_status': 'clear', 'amount_tendered': 5.0},
    {'applicant_name': 'Cole Merriweather', 'form_serial': 'WL-004823', 'application_date': '2025-10-03',
     'age_years': 27, 'residence_months': 2, 'license_kind': 'deer_permit', 'term': 'annual',
     'hunter_ed_card': 'no', 'revocation_status': 'clear', 'amount_tendered': 225.0},
]


def make_case(facts):
    text = ('Counter sheet. Applicant: %s. Age %d. Lived in state %d months. Document: %s (%s). '
            'Date %s. Next blank form %s. Cash received $%.2f.' % (
                facts['applicant_name'], facts['age_years'], facts['residence_months'],
                facts['license_kind'], facts['term'], facts['application_date'],
                facts['form_serial'], facts['amount_tendered']))
    return {'input': text, 'expected': answer_mod.answer(facts)}


class S0882Test(unittest.TestCase):
    def test_expected_values(self):
        a = answer_mod.answer(FACTS[0])
        self.assertEqual(a['decision'], 'issue')
        self.assertEqual(a['fee_due'], 27.0)
        self.assertEqual(a['change_due'], 3.0)
        self.assertEqual(a['expiration_date'], '2025-12-31')
        b = answer_mod.answer(FACTS[1])
        self.assertEqual(b['decision'], 'hold_short_payment')
        self.assertEqual(b['fee_due'], 6.5)
        self.assertEqual(b['change_due'], 5.0)
        self.assertEqual(b['expiration_date'], '2026-03-01')
        c = answer_mod.answer(FACTS[2])
        self.assertEqual(c['decision'], 'deny_hunter_ed')
        self.assertEqual(c['document_type'], 'nonresident_deer_permit')
        self.assertEqual(c['fee_due'], 0.0)
        self.assertEqual(c['change_due'], 225.0)

    def test_valid_pass(self):
        for f in FACTS:
            case = make_case(f)
            self.assertEqual(check.check_grade(case, json.dumps(case['expected'])), [])
            self.assertEqual(check.check_runtime(case['input'], json.dumps(case['expected'])), [])

    def test_bad_outputs_fail(self):
        for f in FACTS:
            case = make_case(f)
            good = dict(case['expected'])
            bads = []
            for k in list(good):
                d = dict(good)
                del d[k]
                bads.append(json.dumps(d))
            d = dict(good); d['holder_name'] = 'x'; bads.append(json.dumps(d))
            d = dict(good); d['fee_due'] = str(good['fee_due']); bads.append(json.dumps(d))
            d = dict(good); d['fee_due'] = good['fee_due'] + 0.01; bads.append(json.dumps(d))
            d = dict(good); d['change_due'] = good['change_due'] + 1; bads.append(json.dumps(d))
            d = dict(good); d['decision'] = 'issue' if good['decision'] != 'issue' else 'deny_age'
            bads.append(json.dumps(d))
            d = dict(good); d['expiration_date'] = '2031-01-01'; bads.append(json.dumps(d))
            d = dict(good); d['document_number'] = good['document_number'][:-1] + '9'; bads.append(json.dumps(d))
            d = dict(good); d['extra'] = 1; bads.append(json.dumps(d))
            bads.append(json.dumps(good) + ' done')
            bads.append('```json\n' + json.dumps(good) + '\n```')
            bads.append('')
            for b in bads:
                self.assertTrue(check.check_grade(case, b), b)

    def test_leap_and_year_end(self):
        facts = dict(FACTS[0], term='three_day', application_date='2024-02-28')
        self.assertEqual(answer_mod.answer(facts)['expiration_date'], '2024-03-01')
        facts = dict(FACTS[0], term='three_day', application_date='2025-12-31')
        self.assertEqual(answer_mod.answer(facts)['expiration_date'], '2026-01-02')

    def test_rule_order(self):
        f = dict(FACTS[0], revocation_status='revoked', age_years=10)
        self.assertEqual(answer_mod.answer(f)['decision'], 'deny_revoked')
        f = dict(FACTS[0], age_years=12)
        self.assertEqual(answer_mod.answer(f)['decision'], 'not_required')
        f = dict(FACTS[2], age_years=11, hunter_ed_card='yes')
        self.assertEqual(answer_mod.answer(f)['decision'], 'deny_age')
        f = dict(FACTS[0], amount_tendered=27.0)
        a = answer_mod.answer(f)
        self.assertEqual(a['decision'], 'issue')
        self.assertEqual(a['change_due'], 0.0)


if __name__ == '__main__':
    unittest.main()
