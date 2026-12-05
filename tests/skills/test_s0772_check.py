import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0772' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0772_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'patient_name': 'Marisol Vandergrift',
    'profile_status': 'profile_on_file',
    'current_meds': [
        {'drug': 'Lisinopril', 'strength': '10 mg'},
        {'drug': 'Metformin', 'strength': '500 mg'},
        {'drug': 'Atorvastatin', 'strength': '20 mg'},
    ],
    'transactions': [
        {'drug': 'Metformin', 'strength': '500 mg', 'event': 'refill'},
        {'drug': 'Lisinopril', 'strength': '20 mg', 'event': 'dose_change'},
        {'drug': 'Amoxicillin', 'strength': '500 mg', 'event': 'new_prescription'},
        {'drug': 'Atorvastatin', 'strength': '20 mg', 'event': 'discontinued'},
    ],
}
TEXT = (
    'PHARMACY PROFILE WORKSHEET - Cedar Hollow Pharmacy\nPatient: Marisol Vandergrift\n'
    'Lookup result: existing patient, profile located\n 1. Lisinopril 10 mg\n 2. Metformin 500 mg\n'
    ' 3. Atorvastatin 20 mg\nIncoming:\n a. Metformin 500 mg - refill\n b. Lisinopril 20 mg - dose change\n'
    ' c. Amoxicillin 500 mg - new Rx\n d. Atorvastatin 20 mg - discontinued\n'
)
EXPECTED = ans.answer(FACTS)
CASE = {'input': TEXT, 'expected': EXPECTED}

FACTS2 = {
    'patient_name': 'Tobias Quillon-Reyes',
    'profile_status': 'no_profile',
    'current_meds': [],
    'transactions': [
        {'drug': 'Sertraline', 'strength': '50 mg', 'event': 'new_prescription'},
        {'drug': 'Cetirizine', 'strength': '10 mg', 'event': 'discontinued'},
    ],
}
TEXT2 = 'Name: Tobias Quillon-Reyes\nnew patient, no profile found\nSertraline 50 mg new prescription\nCetirizine 10 mg discontinued\n'
CASE2 = {'input': TEXT2, 'expected': ans.answer(FACTS2)}


class TestS0772(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual(EXPECTED['final_list_count'], 3)
        self.assertEqual(EXPECTED['profile_action'], 'update_profile')
        self.assertEqual([t['list_action'] for t in EXPECTED['transaction_actions']],
                         ['no_change', 'change_strength', 'add_to_list', 'remove_from_list'])
        self.assertEqual(CASE2['expected']['profile_action'], 'create_profile')
        self.assertEqual(CASE2['expected']['final_list_count'], 1)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_grade(CASE2, json.dumps(CASE2['expected'])), [])
        self.assertEqual(check.check_grade(CASE, '```json\n' + json.dumps(EXPECTED) + '\n```'), [])

    def test_bad_outputs_fail(self):
        good = json.loads(json.dumps(EXPECTED))
        bad = dict(good)
        del bad['final_list_count']
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = dict(good, patient_name='x')
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = dict(good, final_list_count='3')
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = dict(good, final_list_count=True)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = dict(good, patient_name='Marisol Vandergrifu')
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        self.assertTrue(check.check_grade(CASE, json.dumps(good) + ' extra'))
        self.assertTrue(check.check_grade(CASE, ''))
        self.assertTrue(check.check_grade(CASE, '{}'))

    def test_wrong_action_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['transaction_actions'][0]['list_action'] = 'change_strength'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad['profile_action'] = 'create_profile'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad['existing_review'][2]['outcome'] = 'keep'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad['transaction_actions'].pop()
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_runtime_consistency(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['final_list_count'] = 4
        self.assertTrue(check.check_runtime(TEXT, json.dumps(bad)))
        self.assertEqual(check.check_runtime(TEXT, json.dumps(EXPECTED)), [])


if __name__ == '__main__':
    unittest.main()
