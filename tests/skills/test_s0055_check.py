import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0055' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'subject_id': 'S-1042',
    'baseline_date': '2026-03-02',
    'closed_dates': ['2026-03-30', '2026-04-03'],
    'visits': [
        {'name': 'Week 4 Clinic Visit', 'visit_type': 'clinic_visit', 'day': 28, 'window_before': 3, 'window_after': 3, 'nights': 0},
        {'name': 'Liver Biopsy', 'visit_type': 'procedure', 'day': 32, 'window_before': 2, 'window_after': 2, 'nights': 0},
        {'name': 'Observation Stay', 'visit_type': 'inpatient_stay', 'day': 56, 'window_before': 1, 'window_after': 1, 'nights': 2},
    ],
}

INPUT = (
    'ENROLLMENT RECORD: Subject S-1042, baseline (Day 0) 2026-03-02.\n'
    'SITE CALENDAR - closed: 2026-03-30 (maintenance), 2026-04-03 (holiday).\n'
    'Visit | Type | Day | Window | Nights\n'
    'Week 4 Clinic Visit | clinic visit | 28 | -3/+3 | 0\n'
    'Liver Biopsy | procedure | 32 | -2/+2 | 0\n'
    'Observation Stay | inpatient stay | 56 | -1/+1 | 2\n'
)


class TestS0055(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        v = self.expected['visits']
        self.assertEqual(v[0]['scheduled_date'], '2026-03-31')
        self.assertEqual(v[0]['status'], 'moved_within_window')
        self.assertEqual(v[1]['scheduled_date'], '2026-04-04')
        self.assertEqual(v[2]['scheduled_date'], '2026-04-27')
        self.assertEqual(v[2]['end_date'], '2026-04-29')
        self.assertEqual(v[2]['status'], 'on_target')

    def test_no_open_day(self):
        f = copy.deepcopy(FACTS)
        f['closed_dates'] = ['2026-03-29', '2026-03-30', '2026-03-31']
        f['visits'] = [{'name': 'Tight Visit', 'visit_type': 'clinic_visit', 'day': 28, 'window_before': 1, 'window_after': 1, 'nights': 0}]
        r = ans.answer(f)['visits'][0]
        self.assertEqual(r['status'], 'no_open_day')
        self.assertEqual(r['scheduled_date'], '2026-03-30')

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' x'))

    def test_fenced(self):
        self.assertTrue(check.check_grade(self.case, '```json\n' + self.good + '\n```'))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad['visits'][0]['status']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = copy.deepcopy(self.expected)
        bad['subject_id'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = copy.deepcopy(self.expected)
        bad['visits'] = 'none'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad['visits'][1]['end_date'] = 20260404
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = copy.deepcopy(self.expected)
        bad['visits'][2]['end_date'] = '2026-04-28'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad['visits'][0]['name'] = 'week 4 Clinic Visit'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_date_off_by_one(self):
        bad = copy.deepcopy(self.expected)
        bad['visits'][0]['scheduled_date'] = '2026-03-30'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_missing_visit(self):
        bad = copy.deepcopy(self.expected)
        bad['visits'].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
