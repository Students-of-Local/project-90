import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's1080' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('s1080_check', _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

GOOD = {
    'loan_id': 'LN-40218-B',
    'status': 'current',
    'outstanding_principal': 23300.19,
    'interest_accrued': 120.0,
    'fees_outstanding': 0.0,
    'next_due_date': '2025-04-01',
}
CASE = {'input': 'x', 'expected': GOOD}


class TestS1080Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(GOOD)), [])

    def test_bad_status_fails(self):
        bad = dict(GOOD, status='delinquent')
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_principal_fails(self):
        bad = dict(GOOD, outstanding_principal=23300.0)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(GOOD, interest_accrued='120.0')
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_runtime('x', '```json\n' + json.dumps(GOOD) + '\n```'))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ''))


if __name__ == '__main__':
    unittest.main()
