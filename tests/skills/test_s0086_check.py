import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's0086' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('check_s0086', _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {
    'property_name': 'Harbor View Inn',
    'period': 'March 2026',
    'collected_by_method': [{'method': 'card', 'total': 1200.5}, {'method': 'cash', 'total': 300}],
    'expended_by_category': [{'category': 'housekeeping', 'total': 450.25}, {'category': 'utilities', 'total': 610}],
    'total_collected': 1500.5,
    'total_expended': 1060.25,
    'net_balance': 440.25,
}
CASE = {'input': 'x', 'expected': EXPECTED}


def good():
    return json.dumps(EXPECTED)


class T(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, good()), [])

    def test_wrong_net_fails(self):
        bad = dict(EXPECTED, net_balance=440.5)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_name_case_fails(self):
        bad = dict(EXPECTED, property_name='harbor view inn')
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, extra=1)
        self.assertTrue(check.check_runtime('x', json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ''))


if __name__ == '__main__':
    unittest.main()
