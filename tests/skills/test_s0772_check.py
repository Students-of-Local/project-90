import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / 'skills' / 's0772' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0772_' + name, SCRIPTS / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load('check')
ANSWER = _load('answer')

FACTS = {
    'patient_name': 'Marlene Ortiz-Bell',
    'date_of_birth': '1958-07-22',
    'profile_on_file': 'no',
    'as_of_date': '2025-03-10',
    'allergies': ['Penicillin', 'Sulfa'],
    'profile_meds': [],
    'medications': [
        {'drug': 'Zestril', 'strength': '10 mg', 'ingredient': 'lisinopril', 'event': 'filled', 'fill_date': '2025-02-20', 'days_supply': 30},
        {'drug': 'Pen-Vee K', 'strength': '250 mg', 'ingredient': 'penicillin', 'event': 'filled', 'fill_date': '2025-03-01', 'days_supply': 30},
        {'drug': 'Norvasc', 'strength': '5 mg', 'ingredient': 'amlodipine', 'event': 'discontinued', 'fill_date': '2024-12-20', 'days_supply': 30},
    ],
}

INPUT = (
    'PHARMACY PROFILE WORKSHEET   Date: 2025-03-10\n'
    'Patient: Marlene Ortiz-Bell   DOB: 1958-07-22\n'
    'Status: New patient - no profile on file\n'
    'Allergies: Penicillin; Sulfa\n'
    'Meds on file: (none)\n'
    '1. Zestril 10 mg (generic: lisinopril) - filled 2025-02-20, 30 days supply\n'
    '2. Pen-Vee K 250 mg (generic: penicillin) - filled 2025-03-01, 30 days supply\n'
    '3. Norvasc 5 mg (generic: amlodipine) - discontinued; last filled 2024-12-20, 30 days supply\n'
)

EXPECTED = ANSWER.answer(FACTS)
CASE = {'input': INPUT, 'expected': EXPECTED}


def _out(obj):
    return json.dumps(obj)


class TestS0772(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual(EXPECTED['medications'][0]['refill_due'], '2025-03-22')
        self.assertEqual(EXPECTED['medications'][1]['allergy_flag'], 'review')
        self.assertEqual(EXPECTED['medications'][2]['action'], 'skip')
        self.assertEqual(EXPECTED['active_count'], 2)
        self.assertEqual(EXPECTED['profile_action'], 'establish')

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(CASE, _out(EXPECTED)), [])
        self.assertEqual(CHECK.check_runtime(INPUT, _out(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(CHECK.check_grade(CASE, '```json\n' + _out(EXPECTED) + '\n```'), [])

    def test_wrong_date_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['medications'][0]['refill_due'] = '2025-03-21'
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_wrong_status_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['medications'][0]['status'] = 'lapsed'
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad['allergies']
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_first_text_field_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['patient_name'] = 'x'
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['active_count'] = '2'
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))
        bad2 = copy.deepcopy(EXPECTED)
        bad2['active_count'] = True
        self.assertTrue(CHECK.check_grade(CASE, _out(bad2)))

    def test_one_char_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['medications'][1]['drug'] = 'Pen-Vee L'
        self.assertTrue(CHECK.check_grade(CASE, _out(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(CHECK.check_grade(CASE, _out(EXPECTED) + ' junk'))
        self.assertTrue(CHECK.check_grade(CASE, ''))

    def test_inconsistent_count_fails_runtime(self):
        bad = copy.deepcopy(EXPECTED)
        bad['active_count'] = 3
        self.assertTrue(CHECK.check_runtime(INPUT, _out(bad)))

    def test_no_expected_values_in_messages(self):
        bad = copy.deepcopy(EXPECTED)
        bad['medications'][0]['refill_due'] = '2025-03-21'
        bad['medications'][1]['allergy_flag'] = 'none'
        lines = CHECK.check_grade(CASE, _out(bad))
        self.assertTrue(lines)
        joined = ' '.join(lines)
        self.assertNotIn('2025-03-22', joined)
        self.assertNotIn('review', joined)

    def test_maintain_example(self):
        facts = {
            'patient_name': 'Tomas Reilly Nguyen', 'date_of_birth': '1949-11-03',
            'profile_on_file': 'yes', 'as_of_date': '2025-06-15', 'allergies': [],
            'profile_meds': ['Glucophage', 'Lasix', 'Lipitor'],
            'medications': [
                {'drug': 'Glucophage', 'strength': '500 mg', 'ingredient': 'metformin', 'event': 'filled', 'fill_date': '2025-05-01', 'days_supply': 90},
                {'drug': 'Lasix', 'strength': '40 mg', 'ingredient': 'furosemide', 'event': 'filled', 'fill_date': '2025-03-01', 'days_supply': 30},
                {'drug': 'Lipitor', 'strength': '20 mg', 'ingredient': 'atorvastatin', 'event': 'discontinued', 'fill_date': '2025-04-10', 'days_supply': 30},
            ],
        }
        exp = ANSWER.answer(facts)
        self.assertEqual([m['status'] for m in exp['medications']], ['active', 'lapsed', 'inactive'])
        self.assertEqual([m['action'] for m in exp['medications']], ['update', 'update', 'remove'])
        self.assertEqual(exp['medications'][0]['refill_due'], '2025-07-30')
        text = 'Tomas Reilly Nguyen Glucophage 500 mg Lasix 40 mg Lipitor 20 mg'
        case = {'input': text, 'expected': exp}
        self.assertEqual(CHECK.check_grade(case, _out(exp)), [])


if __name__ == '__main__':
    unittest.main()
