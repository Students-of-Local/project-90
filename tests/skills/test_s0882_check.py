import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'skills' / 's0882' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0882_' + name, BASE / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

INPUT = ('LICENSE COUNTER APPLICATION. Applicant: Priya Nandakumar, age 41. Nonresident (out-of-state). '
         'Requested: 3-day fishing license. No certificate shown. Records check: no suspensions on file. '
         'Received 2025-08-30. Form book: next unused WD-004418.')
FACTS = {
    'applicant_name': 'Priya Nandakumar', 'age': 41, 'residency': 'nonresident',
    'document_requested': 'fishing_license_3day', 'safety_certificate': 'no',
    'record_status': 'clear', 'date_received': '2025-08-30', 'next_form_number': 'WD-004418',
}


def make_case(facts, text):
    return {'input': text, 'expected': ans.answer(facts)}


class S0882Test(unittest.TestCase):
    def test_valid(self):
        case = make_case(FACTS, INPUT)
        self.assertEqual(case['expected']['valid_through'], ['2025-09-01'])
        self.assertEqual(case['expected']['fee_usd'], 20)
        self.assertEqual(check.check_grade(case, json.dumps(case['expected'])), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(case['expected'])), [])

    def test_whole_float_fee_ok(self):
        case = make_case(FACTS, INPUT)
        out = dict(case['expected'])
        out['fee_usd'] = 20.0
        self.assertEqual(check.check_grade(case, json.dumps(out)), [])

    def test_denied_case(self):
        facts = dict(FACTS, applicant_name='Teodor Vance Ashby', age=34, residency='resident',
                     document_requested='hunting_license', next_form_number='WD-004417',
                     date_received='2025-09-12')
        text = ('Applicant: Teodor Vance Ashby, age 34. State resident. Requested: hunting license. '
                'Hunter education certificate: none. Received 2025-09-12. Next unused WD-004417.')
        case = make_case(facts, text)
        self.assertEqual(case['expected']['decision'], 'deny_no_safety_certificate')
        self.assertEqual(case['expected']['valid_through'], [])
        self.assertEqual(check.check_grade(case, json.dumps(case['expected'])), [])

    def test_rollover_and_senior(self):
        facts = dict(FACTS, document_requested='game_transport_permit', date_received='2025-12-20')
        self.assertEqual(ans.answer(facts)['valid_through'], ['2026-01-19'])
        facts = dict(FACTS, document_requested='fishing_license_annual', residency='resident', age=71)
        out = ans.answer(facts)
        self.assertEqual(out['fee_usd'], 10)
        self.assertEqual(out['valid_through'], ['2025-12-31'])

    def test_bad_outputs(self):
        case = make_case(FACTS, INPUT)
        good = dict(case['expected'])
        bads = []
        bad = dict(good); bad['fee_usd'] = 10; bads.append(json.dumps(bad))
        bad = dict(good); bad['fee_usd'] = '20'; bads.append(json.dumps(bad))
        bad = dict(good); bad['valid_through'] = ['2025-09-02']; bads.append(json.dumps(bad))
        bad = dict(good); bad['valid_through'] = []; bads.append(json.dumps(bad))
        bad = dict(good); bad['decision'] = 'deny_revoked'; bads.append(json.dumps(bad))
        bad = dict(good); bad['holder_name'] = 'x'; bads.append(json.dumps(bad))
        bad = dict(good); bad['form_number'] = 'WD-004419'; bads.append(json.dumps(bad))
        bad = dict(good); del bad['document']; bads.append(json.dumps(bad))
        bads.append(json.dumps(good) + ' extra')
        bads.append('```json\n' + json.dumps(good) + '\n```')
        bads.append('')
        for b in bads:
            self.assertTrue(check.check_grade(case, b), b)

    def test_wrong_but_consistent_decision_fails_grade(self):
        case = make_case(FACTS, INPUT)
        bad = dict(case['expected'])
        bad['document'] = 'fishing_license_annual'
        bad['fee_usd'] = 60
        bad['valid_through'] = ['2025-12-31']
        self.assertEqual(check.check_runtime(INPUT, json.dumps(bad)), [])
        self.assertTrue(check.check_grade(case, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
