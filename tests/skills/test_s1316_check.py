import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's1316' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('s1316_check', _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    'parts_needed': [{'part_number': 'WP-4410-B', 'part_name': 'Water pump assembly', 'quantity': 1, 'line_total': 84.5}],
    'parts_subtotal': 84.5,
    'labor_cost': 237.5,
    'tax_amount': 5.07,
    'total_cost': 327.07,
    'procedure': [{'step_no': 1, 'action': 'Replace the water pump'}],
}
CASE = {'input': 'x', 'expected': EXPECTED}


class TestS1316Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total_cost=999.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails_runtime(self):
        bad = {k: v for k, v in EXPECTED.items() if k != 'procedure'}
        self.assertTrue(check_runtime('x', json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ''))


if __name__ == '__main__':
    unittest.main()
