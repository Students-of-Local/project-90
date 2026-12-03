import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's1348' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('s1348_check', _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    'input': 'Shop Ridgeline Cycle Works orders from Harbor Supply Co on 2026-03-02. 2 x 700c rear wheel 32H at $45.50 (in stock). 5 x brake pad set road at $6.25 (backorder).',
    'expected': {
        'shop': 'Ridgeline Cycle Works',
        'supplier': 'Harbor Supply Co',
        'order_date': '2026-03-02',
        'order_total': 122.5,
        'lines': [
            {'part_name': '700c rear wheel 32H', 'quantity': 2, 'status': 'order', 'line_total': 91.0},
            {'part_name': 'brake pad set road', 'quantity': 5, 'status': 'backorder', 'line_total': 31.25},
        ],
    },
}

GOOD = json.dumps({
    'shop': 'Ridgeline Cycle Works', 'supplier': 'Harbor Supply Co', 'order_date': '2026-03-02',
    'order_total': 122.5,
    'lines': [
        {'part_name': '700c rear wheel 32H', 'quantity': 2, 'status': 'order', 'line_total': 91.0},
        {'part_name': 'brake pad set road', 'quantity': 5, 'status': 'backorder', 'line_total': 31.25},
    ],
})


class TestS1348(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_bad_total_fails(self):
        bad = json.loads(GOOD)
        bad['order_total'] = 122.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_quantity_as_string_fails(self):
        bad = json.loads(GOOD)
        bad['lines'][0]['quantity'] = '2'
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_status_fails_runtime(self):
        bad = json.loads(GOOD)
        bad['lines'][1]['status'] = 'pending'
        self.assertTrue(check_runtime(CASE['input'], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE['input'], ''))


if __name__ == '__main__':
    unittest.main()
