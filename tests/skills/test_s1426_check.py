import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / 'skills' / 's1426' / 'scripts' / 'check.py'
_spec = importlib.util.spec_from_file_location('s1426_check', _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE_EXPECTED = {
    'plant': 'Ridgeway Biomass Plant',
    'as_of': '2026-03-14',
    'parts': [
        {'part_number': 'BMP-0417-A', 'description': 'Hydraulic Feed Auger Bearing', 'effective_on_hand': 3, 'reorder_decision': 'reorder', 'reorder_quantity': 2, 'inventory_value': 253.5},
        {'part_number': 'BMP-0922-C', 'description': 'Boiler Grate Pin Set', 'effective_on_hand': 14, 'reorder_decision': 'no_reorder', 'reorder_quantity': 0, 'inventory_value': 87.5},
    ],
}
CASE = {'input': 'packet', 'expected': CASE_EXPECTED}
GOOD = json.dumps(CASE_EXPECTED)


class TestS1426Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ''))

    def test_wrong_decision_fails(self):
        bad = json.loads(GOOD)
        bad['parts'][0]['reorder_decision'] = 'no_reorder'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_quantity_type_fails(self):
        bad = json.loads(GOOD)
        bad['parts'][0]['reorder_quantity'] = '2'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_value_off_by_one_char_fails(self):
        bad = json.loads(GOOD)
        bad['parts'][1]['inventory_value'] = 87.4
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_missing_part_fails(self):
        bad = json.loads(GOOD)
        bad['parts'].pop()
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
