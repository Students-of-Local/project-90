import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's1056' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s1056_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load('check')
ANSWER = _load('answer')

FACTS = {
    'documents': [
        {'doc_number': 'INV-20418', 'vendor': 'Harbor Supply Co', 'doc_type': 'invoice',
         'department': 'administration',
         'lines': [{'category': 'office_supplies', 'amount': 212.4},
                   {'category': 'postage_shipping', 'amount': 38.0}]},
        {'doc_number': 'CM-7731', 'vendor': 'Northgate Office Furniture', 'doc_type': 'credit_memo',
         'department': 'warehouse',
         'lines': [{'category': 'equipment', 'amount': 1250.0},
                   {'category': 'repairs', 'amount': 75.5}]},
    ]
}

INPUT = chr(10).join([
    '=== VENDOR INVOICE ===',
    'Harbor Supply Co',
    'Invoice No. INV-20418    Dept: Admin',
    '4 x Black toner cartridges @ 53.10 ........ 212.40',
    '1 x Courier delivery ......................  38.00',
    'Subtotal 250.40   Tax 0.00   Total 250.40',
    '',
    '=== CREDIT MEMO ===',
    'Vendor: Northgate Office Furniture',
    'Credit Memo No. CM-7731   Department: Warehouse',
    'Against invoice INV-5520',
    '1 x Office desk returned ............ (1,250.00)',
    '1 x Servicing fee waived ............. (75.50)',
    'Total credit (1,325.50)',
])

EXPECTED = ANSWER.answer(FACTS)
CASE = {'input': INPUT, 'expected': EXPECTED}


class S1056Check(unittest.TestCase):
    def test_answer_values(self):
        d1, d2 = EXPECTED['documents']
        self.assertEqual(d1['journal'], 'PJ')
        self.assertEqual(d1['cost_center'], '400')
        self.assertEqual(d1['lines'][0]['account'], '6100')
        self.assertEqual(d2['journal'], 'CM')
        self.assertEqual(d2['lines'][0]['side'], 'CR')
        self.assertEqual(d2['lines'][0]['review'], 'yes')
        self.assertEqual(d2['lines'][1]['review'], 'no')

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(CHECK.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_and_float_line_no_pass(self):
        out = json.dumps(EXPECTED).replace('"line_no": 1', '"line_no": 1.0')
        self.assertEqual(CHECK.check_grade(CASE, '```json' + chr(10) + out + chr(10) + '```'), [])

    def test_empty_fails(self):
        self.assertTrue(CHECK.check_grade(CASE, ''))

    def test_junk_appended_fails(self):
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(EXPECTED) + ' ok'))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad['documents'][0]['vendor']
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][0]['doc_number'] = 'x'
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_wrong_types_fail(self):
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][0]['lines'][0]['amount'] = '212.40'
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][0]['lines'][0]['line_no'] = '1'
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][0]['cost_center'] = 400
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_one_char_changes_fail(self):
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][0]['lines'][0]['amount'] = 212.41
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][1]['vendor'] = 'Northgate Office Furnitur'
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_wrong_account_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][0]['lines'][1]['account'] = '6100'
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_wrong_side_and_review_fail(self):
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][1]['lines'][0]['side'] = 'DR'
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][1]['lines'][0]['review'] = 'no'
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_dropped_line_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][0]['lines'].pop()
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))

    def test_dropped_digits_fail(self):
        bad = copy.deepcopy(EXPECTED)
        bad['documents'][1]['lines'][0]['amount'] = 250.0
        self.assertTrue(CHECK.check_grade(CASE, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
