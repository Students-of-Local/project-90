import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's1074' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s1074_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'form_no': 'TF-20417',
    'form_date': '2025-03-14',
    'from_location': 'Main Store',
    'to_location': 'Assembly Line 2',
    'from_account': '1310-02',
    'to_account': '1320-05',
    'approval_limit': 500.0,
    'lines': [
        {'item_code': 'BK-1001', 'description': 'Hex bolt M8', 'movement': 'transfer', 'qty': 200, 'unit_cost': 0.35, 'on_hand': 900, 'reorder_point': 300},
        {'item_code': 'PL-2040', 'description': 'Pallet wrap', 'movement': 'transfer', 'qty': 40, 'unit_cost': 6.5, 'on_hand': 50, 'reorder_point': 20},
        {'item_code': 'GS-3302', 'description': 'Safety gloves', 'movement': 'scrap', 'qty': 12, 'unit_cost': 2.1, 'on_hand': 80, 'reorder_point': 30},
        {'item_code': 'LB-7710', 'description': 'Label roll', 'movement': 'transfer', 'qty': 90, 'unit_cost': 4.0, 'on_hand': 60, 'reorder_point': 10},
    ],
}

TEXT = (
    'HARBOR SUPPLY CO - STOCK MOVEMENT LOG\n'
    'Transfer form no: TF-20417    Date: 2025-03-14\n'
    'Issuing location: Main Store (GL 1310-02)\n'
    'Receiving location: Assembly Line 2 (GL 1320-05)\n'
    'Supervisor sign-off needed when form total is over $500.00\n\n'
    'BK-1001  Hex bolt M8  XFER 200 0.35 900 300\n'
    'PL-2040  Pallet wrap  XFER 40 6.50 50 20\n'
    'GS-3302  Safety gloves  SCRAP 12 2.10 80 30\n'
    'LB-7710  Label roll  XFER 90 4.00 60 10\n'
)


class TestS1074(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': TEXT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual([l['status'] for l in e['lines']], ['ok', 'reorder_needed', 'not_a_transfer', 'short_stock'])
        self.assertEqual(e['total_units'], 300)
        self.assertAlmostEqual(e['total_value'], 570.0)
        self.assertEqual(e['supervisor_signoff'], 'required')
        self.assertEqual(e['debit_account'], '1320-05')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(TEXT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, '```json\n' + self.good + '\n```'), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' extra'))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad['total_units']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['form_no'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['lines'][0]['qty_to_post'] = '200'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad['total_units'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['lines'][1]['status'] = 'ok'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_swapped_accounts_fail(self):
        bad = copy.deepcopy(self.expected)
        bad['debit_account'], bad['credit_account'] = bad['credit_account'], bad['debit_account']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['lines'][3]['line_value'] = 241.0
        bad['total_value'] = 571.0
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad['form_date'] = '2025-03-15'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_total_runtime_fix_no_leak(self):
        bad = copy.deepcopy(self.expected)
        bad['total_value'] = 999.0
        fixes = check.check_runtime(TEXT, json.dumps(bad))
        self.assertTrue(fixes)
        joined = ' '.join(fixes)
        self.assertNotIn('570', joined)

    def test_scrap_posted_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['lines'][2]['qty_to_post'] = 12
        self.assertTrue(check.check_runtime(TEXT, json.dumps(bad)))

    def test_boundary_rules(self):
        facts = copy.deepcopy(FACTS)
        facts['lines'] = [
            {'item_code': 'A-1', 'description': 'd', 'movement': 'transfer', 'qty': 70, 'unit_cost': 1.0, 'on_hand': 100, 'reorder_point': 30},
            {'item_code': 'A-2', 'description': 'd', 'movement': 'transfer', 'qty': 60, 'unit_cost': 1.0, 'on_hand': 60, 'reorder_point': 0},
        ]
        facts['approval_limit'] = 130.0
        out = ans.answer(facts)
        self.assertEqual([l['status'] for l in out['lines']], ['ok', 'ok'])
        self.assertEqual(out['supervisor_signoff'], 'not_required')


if __name__ == '__main__':
    unittest.main()
