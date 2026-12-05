import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0644' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0644_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')

FACTS = {
    'course': 'GEOG 2310 World Regions',
    'term': 'Fall 2025',
    'sessions_held': 8,
    'unexcused_limit': 2,
    'assessments': [
        {'name': 'Quiz 1', 'max_points': 10},
        {'name': 'Quiz 2', 'max_points': 10},
        {'name': 'Midterm', 'max_points': 30},
        {'name': 'Map Project', 'max_points': 20},
        {'name': 'Final', 'max_points': 30},
    ],
    'students': [
        {'student_id': 'S-4410', 'name': 'Okafor, Dana', 'attendance': 'P P A L P E P P',
         'scores': ['9', '8.5', '24', 'M', '27'], 'form_status': 'received'},
        {'student_id': 'S-4417', 'name': 'Lindqvist, Pavel', 'attendance': 'A P A A P P L P',
         'scores': ['10', '9', '27', '18', '26'], 'form_status': 'outstanding'},
        {'student_id': 'S-4420', 'name': 'Reyes, Mina', 'attendance': 'P P A A P P P P',
         'scores': ['8', '7', '27', '17', '27'], 'form_status': 'received'},
    ],
}

INPUT = (
    'GEOG 2310 World Regions - Fall 2025\nClass meetings held: 8\n'
    'Policy: more than 2 unexcused absences = at risk.\n'
    'S-4410 | Okafor, Dana | P P A L P E P P | 9 | 8.5 | 24 | M | 27 | received\n'
    'S-4417 | Lindqvist, Pavel | A P A A P P L P | 10 | 9 | 27 | 18 | 26 | outstanding\n'
    'S-4420 | Reyes, Mina | P P A A P P P P | 8 | 7 | 27 | 17 | 27 | received\n'
)


class TestS0644(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        s = self.expected['students']
        self.assertEqual(s[0]['attended'], 6)
        self.assertEqual(s[0]['letter'], 'D')
        self.assertEqual(s[0]['record_status'], 'missing_score')
        self.assertEqual(s[1]['attendance_flag'], 'at_risk')
        self.assertEqual(s[1]['letter'], 'A')
        self.assertEqual(s[2]['attendance_flag'], 'warning')
        self.assertEqual(s[2]['points_earned'], 86.0)
        self.assertEqual(self.expected['incomplete_records'], 2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, '```json\n' + self.good + '\n```'), [])

    def test_whole_float_for_int(self):
        obj = copy.deepcopy(self.expected)
        obj['students'][0]['attended'] = 6.0
        self.assertEqual(check.check_grade(self.case, json.dumps(obj)), [])

    def test_wrong_letter(self):
        obj = copy.deepcopy(self.expected)
        obj['students'][0]['letter'] = 'C'
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))

    def test_wrong_points(self):
        obj = copy.deepcopy(self.expected)
        obj['students'][0]['points_earned'] = 68.4
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))

    def test_wrong_flag(self):
        obj = copy.deepcopy(self.expected)
        obj['students'][2]['attendance_flag'] = 'ok'
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))

    def test_wrong_status(self):
        obj = copy.deepcopy(self.expected)
        obj['students'][1]['record_status'] = 'complete'
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))

    def test_dropped_field(self):
        obj = copy.deepcopy(self.expected)
        del obj['students'][0]['excused']
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))
        obj = copy.deepcopy(self.expected)
        del obj['incomplete_records']
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))

    def test_first_text_field_x(self):
        obj = copy.deepcopy(self.expected)
        obj['students'][0]['student_id'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))

    def test_wrong_types(self):
        obj = copy.deepcopy(self.expected)
        obj['students'][0]['attended'] = '6'
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))
        obj = copy.deepcopy(self.expected)
        obj['students'][0]['points_earned'] = '68.5'
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))
        obj = copy.deepcopy(self.expected)
        obj['incomplete_records'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))
        obj = copy.deepcopy(self.expected)
        obj['students'][0]['attended'] = 6.4
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))

    def test_one_char_change(self):
        bad = self.good.replace('S-4417', 'S-4418', 1)
        self.assertTrue(check.check_grade(self.case, bad))

    def test_junk_and_empty(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' junk'))
        self.assertTrue(check.check_grade(self.case, ''))
        self.assertTrue(check.check_grade(self.case, '{}'))

    def test_runtime_count_mismatch(self):
        obj = copy.deepcopy(self.expected)
        obj['students'][0]['attended'] = 5
        self.assertTrue(check.check_runtime(INPUT, json.dumps(obj)))

    def test_runtime_extra_key(self):
        obj = copy.deepcopy(self.expected)
        obj['students'][0]['percent'] = 68.5
        self.assertTrue(check.check_runtime(INPUT, json.dumps(obj)))

    def test_answer_second_layout(self):
        facts = {
            'course': 'GEOG 1101 Physical Geography Lab', 'term': 'Spring 2026',
            'sessions_held': 6, 'unexcused_limit': 1,
            'assessments': [{'name': 'Lab 1', 'max_points': 20}, {'name': 'Lab 2', 'max_points': 20},
                            {'name': 'Field Report', 'max_points': 30}, {'name': 'Exam', 'max_points': 30}],
            'students': [
                {'student_id': 'S-7109', 'name': 'Brandt, Tomas', 'attendance': 'A,P,A,E,P,P',
                 'scores': ['15', 'M', 'M', '20'], 'form_status': 'outstanding'},
                {'student_id': 'S-7102', 'name': 'Lindgren, Ayesha', 'attendance': 'P,P,L,P,P,P',
                 'scores': ['18', '17.5', '26', '27'], 'form_status': 'received'},
            ],
        }
        res = answer_mod.answer(facts)
        self.assertEqual(res['students'][0]['record_status'], 'missing_both')
        self.assertEqual(res['students'][0]['letter'], 'F')
        self.assertEqual(res['students'][1]['letter'], 'B')
        self.assertEqual(res['students'][1]['attendance_flag'], 'ok')
        self.assertEqual(res['incomplete_records'], 1)


if __name__ == '__main__':
    unittest.main()
