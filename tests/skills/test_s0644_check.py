import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / 'skills' / 's0644' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0644_' + name, SCRIPTS / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'course_code': 'GEOG 210',
    'midterm_weight': 30,
    'final_weight': 40,
    'lab_weight': 30,
    'a_cut': 90,
    'b_cut': 80,
    'c_cut': 70,
    'd_cut': 60,
    'max_absences': 3,
    'students': [
        {'student_id': 'S10482', 'name': 'Okafor, Dana', 'attendance_marks': 'PPAPLPPAPP', 'midterm': 84, 'final_exam': 91, 'lab_average': 88.5, 'status': 'enrolled'},
        {'student_id': 'S10517', 'name': 'Lindqvist, Maren', 'attendance_marks': 'PAAPAAPAPP', 'midterm': 72, 'final_exam': 65, 'lab_average': 70, 'status': 'enrolled'},
        {'student_id': 'S10533', 'name': 'Ibarra, Sol', 'attendance_marks': 'PPPAAAAAAA', 'midterm': 55, 'final_exam': 0, 'lab_average': 60, 'status': 'withdrawn'},
        {'student_id': 'S10561', 'name': 'Vance, Pru', 'attendance_marks': 'PPPPPPLPPP', 'midterm': 90, 'final_exam': 0, 'lab_average': 92, 'status': 'incomplete'},
    ],
}

INPUT = (
    'GEOG 210 Human Geography - Section 02 Gradebook Export\n'
    'Policy: midterm 30%, final exam 40%, lab average 30%.\n'
    'Letter cutoffs: A 90, B 80, C 70, D 60, below 60 is F.\n'
    'Absence limit: more than 3 absences requires an absence report.\n\n'
    'ID | Name | Attendance | Midterm | Final | Lab Avg | Status\n'
    'S10482 | Okafor, Dana | PPAPLPPAPP | 84 | 91 | 88.5 | Enrolled\n'
    'S10517 | Lindqvist, Maren | PAAPAAPAPP | 72 | 65 | 70 | Enrolled\n'
    'S10533 | Ibarra, Sol | PPPAAAAAAA | 55 | 0 | 60 | Withdrawn\n'
    'S10561 | Vance, Pru | PPPPPPLPPP | 90 | 0 | 92 | Incomplete\n'
)


class TestS0644(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_hand_values(self):
        s = self.expected['students']
        self.assertEqual(s[0]['weighted_score'], 88.2)
        self.assertEqual(s[0]['letter_grade'], 'B')
        self.assertEqual(s[1]['letter_grade'], 'D')
        self.assertEqual(s[1]['required_record'], 'absence_report')
        self.assertEqual(s[2]['letter_grade'], 'W')
        self.assertEqual(s[3]['required_record'], 'incomplete_form')
        self.assertEqual(self.expected['enrolled_count'], 2)
        self.assertEqual(self.expected['flagged_count'], 3)

    def test_good_passes(self):
        self.assertEqual(check.check_runtime(INPUT, self.good), [])
        self.assertEqual(check.check_grade(self.case, self.good), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_fence_and_junk(self):
        self.assertTrue(check.check_grade(self.case, '```json\n' + self.good + '\n```'))
        self.assertTrue(check.check_grade(self.case, self.good + ' done'))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad['students'][0]['letter_grade']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        del bad['flagged_count']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = copy.deepcopy(self.expected)
        bad['course_code'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_types(self):
        bad = copy.deepcopy(self.expected)
        bad['students'][0]['absences'] = '2'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad['enrolled_count'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_value_changes(self):
        bad = copy.deepcopy(self.expected)
        bad['students'][0]['weighted_score'] = 88.1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad['students'][1]['required_record'] = 'none'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad['students'][0]['name'] = 'Okafor, Dan'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_late_counted_as_absence_is_caught_at_runtime(self):
        bad = copy.deepcopy(self.expected)
        bad['students'][3]['absences'] = 1
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(fixes)
        for line in fixes:
            self.assertNotIn('"absences": 0', line)

    def test_inconsistent_counts(self):
        bad = copy.deepcopy(self.expected)
        bad['flagged_count'] = 1
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_one_char_change(self):
        bad = self.good.replace('68.6', '68.5')
        self.assertTrue(check.check_grade(self.case, bad))


if __name__ == '__main__':
    unittest.main()
