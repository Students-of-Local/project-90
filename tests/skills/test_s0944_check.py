import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0944' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')
check_grade = check.check_grade
check_runtime = check.check_runtime

INPUT = '''HOUSING PACKET - Fall Term, Birch Hall
ROOM INVENTORY
Room | Wing | Beds | Held beds | Type | Status
101 | North Wing | 2 | 1 | standard | available
102 | North Wing | 2 | 0 | standard | out of service
103 | North Wing | 1 | 0 | ADA accessible | available
201 | South Wing | 2 | 0 | standard | available
APPLICANTS
App# | Name | Wing | Year | ADA
12 | Dana Whitfield | North Wing | junior | ADA: none
07 | Priya Natarajan | North Wing | senior | ADA: none
15 | Lee Ann Cho | North Wing | first-year | ADA: required
09 | Omar Haddad | South Wing | sophomore | ADA: none
11 | Tom Brisk | North Wing | first-year | ADA: none
'''

FACTS = {
    'students': [
        {'name': 'Dana Whitfield', 'eligible_wing': 'north_wing', 'class_year': 'junior', 'app_no': 12, 'accessibility_need': 'none'},
        {'name': 'Priya Natarajan', 'eligible_wing': 'north_wing', 'class_year': 'senior', 'app_no': 7, 'accessibility_need': 'none'},
        {'name': 'Lee Ann Cho', 'eligible_wing': 'north_wing', 'class_year': 'first_year', 'app_no': 15, 'accessibility_need': 'required'},
        {'name': 'Omar Haddad', 'eligible_wing': 'south_wing', 'class_year': 'sophomore', 'app_no': 9, 'accessibility_need': 'none'},
        {'name': 'Tom Brisk', 'eligible_wing': 'north_wing', 'class_year': 'first_year', 'app_no': 11, 'accessibility_need': 'none'},
    ],
    'rooms': [
        {'number': 101, 'wing': 'north_wing', 'beds': 2, 'held_beds': 1, 'room_type': 'standard', 'status': 'available'},
        {'number': 102, 'wing': 'north_wing', 'beds': 2, 'held_beds': 0, 'room_type': 'standard', 'status': 'out_of_service'},
        {'number': 103, 'wing': 'north_wing', 'beds': 1, 'held_beds': 0, 'room_type': 'accessible', 'status': 'available'},
        {'number': 201, 'wing': 'south_wing', 'beds': 2, 'held_beds': 0, 'room_type': 'standard', 'status': 'available'},
    ],
}

EXPECTED = {'assignments': [
    {'name': 'Dana Whitfield', 'status': 'waitlisted', 'room_number': 0},
    {'name': 'Priya Natarajan', 'status': 'assigned', 'room_number': 101},
    {'name': 'Lee Ann Cho', 'status': 'assigned', 'room_number': 103},
    {'name': 'Omar Haddad', 'status': 'assigned', 'room_number': 201},
    {'name': 'Tom Brisk', 'status': 'waitlisted', 'room_number': 0},
]}

CASE = {'input': INPUT, 'expected': EXPECTED}


def dump(o):
    return json.dumps(o)


class TestS0944(unittest.TestCase):
    def test_answer_matches_expected(self):
        self.assertEqual(answer_mod.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, dump(EXPECTED)), [])
        self.assertEqual(check_runtime(INPUT, dump(EXPECTED)), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check_grade(CASE, '```json\n' + dump(EXPECTED) + '\n```'), [])

    def test_wrong_room(self):
        bad = json.loads(dump(EXPECTED))
        bad['assignments'][3]['room_number'] = 101
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_waitlist_flipped(self):
        bad = json.loads(dump(EXPECTED))
        bad['assignments'][0] = {'name': 'Dana Whitfield', 'status': 'assigned', 'room_number': 102}
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_name_changed(self):
        bad = json.loads(dump(EXPECTED))
        bad['assignments'][0]['name'] = 'x'
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_string_room(self):
        bad = json.loads(dump(EXPECTED))
        bad['assignments'][1]['room_number'] = '101'
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_dropped_key(self):
        bad = json.loads(dump(EXPECTED))
        del bad['assignments'][1]['status']
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_order_swapped(self):
        bad = json.loads(dump(EXPECTED))
        bad['assignments'].reverse()
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_junk_and_empty(self):
        self.assertTrue(check_grade(CASE, dump(EXPECTED) + 'x'))
        self.assertTrue(check_grade(CASE, ''))
        self.assertTrue(check_grade(CASE, '{}'))

    def test_inconsistent_status(self):
        bad = json.loads(dump(EXPECTED))
        bad['assignments'][0]['room_number'] = 101
        self.assertTrue(check_runtime(INPUT, dump(bad)))


if __name__ == '__main__':
    unittest.main()
