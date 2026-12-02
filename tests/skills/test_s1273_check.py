import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's1273' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('s1273_check', _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {'employer': 'Harbor Supply Co', 'quarter': 'Q2', 'social_security_tax': 11160.0, 'medicare_tax': 3378.5, 'total_tax_liability': 36038.5, 'balance_due': -3961.5, 'due_date': '2026-07-31', 'filing_status': 'not_yet_filed'}
CASE = {'input': 'x', 'expected': EXPECTED}


class TestS1273(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_missing_key_fails(self):
        bad = dict(EXPECTED)
        del bad['balance_due']
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, social_security_tax='11160.0')
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = dict(EXPECTED, balance_due=-3961.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_not_json_fails(self):
        self.assertTrue(check_runtime(CASE['input'], '```json\n{}\n```'))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ''))


if __name__ == '__main__':
    unittest.main()
