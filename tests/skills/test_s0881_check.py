import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'skills' / 's0881' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')

INPUT = (
    'SHIFT LOG - Harbor Supply Co\n'
    'Date: 2025-03-14   Officer: Dana Whitfield\n'
    '21:05 North Lot - rounds completed, all quiet\n'
    '21:40 Loading Dock 4 - visitor signed in, courier from Ames Freight\n'
    '22:15 Gate B - gate arm snapped, driver says truck hit it\n'
    '23:30 Warehouse 2 - trespasser found inside after hours, escorted out\n'
)
FACTS = {
    'officer': 'Dana Whitfield',
    'site': 'Harbor Supply Co',
    'shift_date': '2025-03-14',
    'entries': [
        {'time': '21:05', 'location': 'North Lot', 'event_type': 'patrol'},
        {'time': '21:40', 'location': 'Loading Dock 4', 'event_type': 'visitor_sign_in'},
        {'time': '22:15', 'location': 'Gate B', 'event_type': 'equipment_damage'},
        {'time': '23:30', 'location': 'Warehouse 2', 'event_type': 'unauthorized_person'},
    ],
}
EXPECTED = answer_mod.answer(FACTS)
CASE = {'input': INPUT, 'expected': EXPECTED}


class CheckTests(unittest.TestCase):
    def test_expected_shape(self):
        self.assertEqual(EXPECTED['activity_count'], 2)
        self.assertEqual(EXPECTED['irregularity_count'], 2)
        self.assertEqual(EXPECTED['incident_report_required'], 'yes')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_valid_passes(self):
        out = '```json\n' + json.dumps(EXPECTED) + '\n```'
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ''))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + ' thanks'))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad['site']
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['officer'] = 'x'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_count_as_string_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['activity_count'] = '2'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_count_as_bool_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['activity_count'] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_category_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['entries'][2]['event_type'] = 'property_damage'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_section_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['entries'][0]['section'] = 'irregularity'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_one_char_changed_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['entries'][1]['location'] = 'Loading Dock 5'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_case_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['site'] = 'harbor supply co'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_entry_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['entries'] = bad['entries'][:-1]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_flag_wrong_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['incident_report_required'] = 'no'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_quiet_shift(self):
        facts = {
            'officer': 'Marcus Odell',
            'site': 'Pinecrest Medical Plaza',
            'shift_date': '14 Mar 2025',
            'entries': [
                {'time': '2200', 'location': 'Lobby', 'event_type': 'equipment_check'},
                {'time': '2310', 'location': 'Parking Deck level 2', 'event_type': 'patrol'},
            ],
        }
        text = ('Pinecrest Medical Plaza night report\nofficer: Marcus Odell | 14 Mar 2025\n'
                '2200 Lobby: radio tested\n2310 Parking Deck level 2: perimeter walk\n')
        exp = answer_mod.answer(facts)
        case = {'input': text, 'expected': exp}
        self.assertEqual(exp['incident_report_required'], 'no')
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])
        bad = copy.deepcopy(exp)
        bad['incident_report_required'] = 'yes'
        self.assertTrue(check.check_grade(case, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
