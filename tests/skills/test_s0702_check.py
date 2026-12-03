import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0702' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'school_name': 'Maple Grove Elementary',
    'unit_title': 'Pattern Park',
    'guideline_name': 'State Early Learning Standards',
    'required_minutes': 90,
    'standards': [
        {'code': 'K.CC.1', 'domain': 'math', 'week': 1},
        {'code': 'K.RF.2', 'domain': 'literacy', 'week': 2},
        {'code': 'K.SE.1', 'domain': 'social_emotional', 'week': 3},
    ],
    'activities': [
        {'name': 'Counting Bear Sort', 'standard_code': 'K.CC.1', 'minutes': 40, 'objective_wording': 'measurable', 'materials': 'manipulatives'},
        {'name': 'Rhyme Time Circle', 'standard_code': 'K.RF.3', 'minutes': 30, 'objective_wording': 'needs_rewrite', 'materials': 'picture_cards'},
        {'name': 'Feelings Check-In', 'standard_code': 'K.SE.1', 'minutes': 25, 'objective_wording': 'measurable', 'materials': 'visual_schedule'},
    ],
}

INPUT = (
    'Maple Grove Elementary - Kindergarten Special Education\n'
    'Unit plan draft: Pattern Park\n'
    'Guideline: State Early Learning Standards\n'
    'Requirement: at least 90 minutes per week on activities aligned to a standard.\n\n'
    'Code | Domain | Pacing week\nK.CC.1 | counting | 1\nK.RF.2 | reading | 2\nK.SE.1 | feelings | 3\n\n'
    '1. Counting Bear Sort | code K.CC.1 | 40 min | Student will count to 10 | counting bears\n'
    '2. Rhyme Time Circle | code K.RF.3 | 30 min | Student will understand rhymes | picture cards\n'
    '3. Feelings Check-In | code K.SE.1 | 25 min | Student will name 3 feelings | visual schedule\n'
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e['total_minutes'], 95)
        self.assertEqual(e['aligned_minutes'], 65)
        self.assertEqual(e['minutes_status'], 'short')
        self.assertEqual(e['minutes_short_by'], 25)
        self.assertEqual(e['activities'][1]['action'], 'fix_both')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_whole_float_ok(self):
        o = copy.deepcopy(self.expected)
        o['total_minutes'] = 95.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_fenced_fails(self):
        self.assertTrue(check.check_grade(self.case, '```json\n' + self.good + '\n```'))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' extra'))

    def test_dropped_field_fails(self):
        o = copy.deepcopy(self.expected)
        del o['aligned_minutes']
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_name_x_fails(self):
        o = copy.deepcopy(self.expected)
        o['activities'][0]['name'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_type_fails(self):
        o = copy.deepcopy(self.expected)
        o['activities'][0]['week'] = '1'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o['total_minutes'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_wrong_value_fails(self):
        o = copy.deepcopy(self.expected)
        o['activities'][0]['week'] = 2
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o['total_minutes'] = 94
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_name_char_change_fails(self):
        o = copy.deepcopy(self.expected)
        o['activities'][1]['name'] = 'Rhyme Time Circl'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_inconsistent_action_fails(self):
        o = copy.deepcopy(self.expected)
        o['activities'][1]['action'] = 'ready'
        self.assertTrue(check.check_runtime(INPUT, json.dumps(o)))

    def test_materials_order_fails(self):
        o = copy.deepcopy(self.expected)
        o['materials'][0], o['materials'][1] = o['materials'][1], o['materials'][0]
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_meets_boundary(self):
        f = copy.deepcopy(FACTS)
        f['required_minutes'] = 65
        e = ans.answer(f)
        self.assertEqual(e['minutes_status'], 'meets')
        self.assertEqual(e['minutes_short_by'], 0)


if __name__ == '__main__':
    unittest.main()
