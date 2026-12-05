import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0819' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0819_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'report_date': '2025-06-10',
    'patients': [
        {'patient_name': 'Dana Whitfield', 'last_visit_date': '2025-01-15', 'recall_type': 'perio_maintenance', 'appointment': 'not_booked', 'reminders_sent': 0},
        {'patient_name': 'Tom Reyes', 'last_visit_date': '2024-11-30', 'recall_type': 'adult_prophy', 'appointment': 'booked', 'reminders_sent': 0},
        {'patient_name': 'Priya Nandakumar', 'last_visit_date': '2023-02-28', 'recall_type': 'adult_prophy', 'appointment': 'not_booked', 'reminders_sent': 3},
        {'patient_name': 'Lee Park', 'last_visit_date': '2025-04-02', 'recall_type': 'annual_exam', 'appointment': 'not_booked', 'reminders_sent': 0},
    ],
}
INPUT = (
    'Recall report run 2025-06-10\n'
    'Dana Whitfield | 2025-01-15 | Perio maintenance | none | 0\n'
    'Tom Reyes | 2024-11-30 | Adult prophy | booked | 0\n'
    'Priya Nandakumar | 2023-02-28 | Adult prophy | none | 3\n'
    'Lee Park | 2025-04-02 | Annual exam only | none | 0\n'
)


class RecallCheck(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}

    def test_expected_values(self):
        p = self.expected['patients']
        self.assertEqual(p[0]['due_date'], '2025-04-15')
        self.assertEqual(p[0]['days_overdue'], 56)
        self.assertEqual(p[1]['status'], 'scheduled')
        self.assertEqual(p[2]['days_overdue'], 652)
        self.assertEqual(p[2]['action'], 'move_to_inactive')
        self.assertEqual(p[3]['status'], 'not_due')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])

    def test_fenced_valid_passes(self):
        out = '```json\n' + json.dumps(self.expected) + '\n```'
        self.assertEqual(check.check_grade(self.case, out), [])

    def test_month_end_clamp(self):
        f = {'report_date': '2025-03-03', 'patients': [
            {'patient_name': 'Harbor Vance', 'last_visit_date': '2024-08-31', 'recall_type': 'high_caries_risk', 'appointment': 'not_booked', 'reminders_sent': 1}]}
        r = ans.answer(f)['patients'][0]
        self.assertEqual(r['due_date'], '2024-12-31')
        self.assertEqual(r['action'], 'phone_call')
        f2 = {'report_date': '2025-03-03', 'patients': [
            {'patient_name': 'A B', 'last_visit_date': '2024-08-31', 'recall_type': 'adult_prophy', 'appointment': 'not_booked', 'reminders_sent': 0}]}
        self.assertEqual(ans.answer(f2)['patients'][0]['due_date'], '2025-02-28')

    def test_wrong_variants_fail(self):
        good = self.expected
        bad = json.loads(json.dumps(good))
        bad['patients'][0]['days_overdue'] = 57
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad['patients'][0]['action'] = 'phone_call'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad['patients'][3]['due_date'] = '2026-04-03'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad['patients'][1]['patient_name'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad['patients'][2]['days_overdue'] = '652'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        del bad['patients'][0]['status']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(good))
        bad['patients'].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + ' ok'))
        self.assertTrue(check.check_grade(self.case, ''))
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected)[:-1]))

    def test_runtime_consistency(self):
        bad = json.loads(json.dumps(self.expected))
        bad['patients'][0]['status'] = 'inactive'
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
