import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's0071' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('s0071_check', _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    'input': 'Site "Harbor Ridge Wind Farm": 3 repairs at 1200.00 each; 10 preventive maintenance visits at 250.50 each; contingency 5%.',
    'expected': {
        'site': 'Harbor Ridge Wind Farm',
        'line_items': [
            {'category': 'repair', 'quantity': 3, 'unit_cost': 1200.0, 'subtotal': 3600.0},
            {'category': 'preventive_maintenance', 'quantity': 10, 'unit_cost': 250.5, 'subtotal': 2505.0},
        ],
        'contingency': 305.25,
        'total': 6410.25,
    },
}

GOOD = json.dumps({
    'site': 'Harbor Ridge Wind Farm',
    'line_items': [
        {'category': 'repair', 'quantity': 3, 'unit_cost': 1200.0, 'subtotal': 3600.0},
        {'category': 'preventive_maintenance', 'quantity': 10, 'unit_cost': 250.5, 'subtotal': 2505.0},
    ],
    'contingency': 305.25,
    'total': 6410.25,
})


class TestS0071(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ''))

    def test_fenced_fails(self):
        self.assertTrue(mod.check_grade(CASE, '```json\n' + GOOD + '\n```'))

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad['total'] = 6410.26
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad['total'] = '6410.25'
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_category_fails(self):
        bad = json.loads(GOOD)
        bad['line_items'][0]['category'] = 'x'
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
