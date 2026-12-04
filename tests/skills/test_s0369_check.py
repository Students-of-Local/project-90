import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'skills' / 's0369' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {'controls': [
    {'control_name': 'AC-2 Account Review', 'indicator': 'reviewed (%)',
     'direction': 'higher_better', 'target': 95, 'measured': 91},
    {'control_name': 'SI-2 Patch Management', 'indicator': 'days',
     'direction': 'lower_better', 'target': 7, 'measured': 8},
    {'control_name': 'CP-9 Backup Verification', 'indicator': 'restores (%)',
     'direction': 'higher_better', 'target': 98, 'measured': 99},
]}
TEXT = ('AC-2 Account Review | at least 95 | measured 91\n'
        'SI-2 Patch Management | at most 7 | measured 8\n'
        'CP-9 Backup Verification | at least 98 | measured 99')


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {'input': TEXT, 'expected': self.exp}
        self.good = json.dumps(self.exp)

    def test_answer_values(self):
        self.assertEqual([a['rating'] for a in self.exp['assessments']],
                         ['needs_improvement', 'ineffective', 'effective'])
        self.assertEqual(self.exp['overall'], 'at_risk')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' ok'))

    def test_fenced_fails(self):
        self.assertTrue(check.check_grade(self.case, '```json\n' + self.good + '\n```'))

    def test_wrong_rating_fails(self):
        bad = json.loads(self.good)
        bad['assessments'][0]['rating'] = 'effective'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_count_type_fails(self):
        bad = json.loads(self.good)
        bad['effective_count'] = '1'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad['overall']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = json.loads(self.good)
        bad['assessments'][1]['control_name'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_boundaries(self):
        f = {'controls': [
            {'control_name': 'A', 'indicator': 'i', 'direction': 'higher_better', 'target': 90, 'measured': 81},
            {'control_name': 'B', 'indicator': 'i', 'direction': 'lower_better', 'target': 10, 'measured': 11},
            {'control_name': 'C', 'indicator': 'i', 'direction': 'lower_better', 'target': 0, 'measured': 1},
        ]}
        r = [a['rating'] for a in ans.answer(f)['assessments']]
        self.assertEqual(r, ['needs_improvement', 'needs_improvement', 'ineffective'])


if __name__ == '__main__':
    unittest.main()
