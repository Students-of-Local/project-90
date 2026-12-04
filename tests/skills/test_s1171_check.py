import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's1171' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('s1171_check', _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    'input': 'Account: Harbor Supply Co ...',
    'expected': {'account_name': 'Harbor Supply Co', 'closing_balance': 1375.25, 'commission': 10485.0},
}


class TestS1171(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps({'account_name': 'Harbor Supply Co', 'closing_balance': 1375.25, 'commission': 10485.0})
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_balance_fails(self):
        bad = json.dumps({'account_name': 'Harbor Supply Co', 'closing_balance': 1375.26, 'commission': 10485.0})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({'account_name': 'Harbor Supply Co', 'closing_balance': '1375.25', 'commission': 10485.0})
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({'account_name': 'Harbor Supply Co', 'closing_balance': 1375.25, 'commission': 10485.0, 'note': 'x'})
        self.assertTrue(check_runtime(CASE['input'], bad))

    def test_not_json_fails(self):
        self.assertTrue(check_grade(CASE, 'closing 1375.25'))


if __name__ == '__main__':
    unittest.main()
