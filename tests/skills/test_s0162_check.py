import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0162' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0162_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')

LABELS = {
    'commercial_invoice': 'Commercial Invoice',
    'packing_list': 'Packing List',
    'certificate_of_origin': 'Certificate of Origin',
    'bill_of_lading': 'Ocean Bill of Lading',
    'air_waybill': 'Air Waybill (AWB)',
    'truck_manifest': 'Truck Manifest',
    'isf_filing': 'ISF 10+2 Filing',
    'cargo_release': 'Cargo Release (CBP Form 3461)',
    'entry_summary': 'Entry Summary (CBP Form 7501)',
}
STATUS = {'on_file': 'received, complete', 'incomplete': 'received, incomplete', 'not_received': 'not received'}

FACTS = {
    'shipment_ref': 'SHP-48213',
    'importer': 'Harbor Supply Co',
    'supplier': 'Lian Textile Works',
    'origin_country': 'Vietnam',
    'mode': 'ocean',
    'fta_preference': 'no_preference',
    'documents': [
        {'doc_type': 'commercial_invoice', 'status': 'on_file'},
        {'doc_type': 'packing_list', 'status': 'not_received'},
        {'doc_type': 'certificate_of_origin', 'status': 'not_received'},
        {'doc_type': 'bill_of_lading', 'status': 'incomplete'},
        {'doc_type': 'isf_filing', 'status': 'not_received'},
        {'doc_type': 'cargo_release', 'status': 'not_received'},
        {'doc_type': 'air_waybill', 'status': 'not_received'},
    ],
}

FACTS2 = {
    'shipment_ref': 'BRK-7731',
    'importer': 'Northgate Tool & Die Inc',
    'supplier': 'Casa Metalurgica del Norte',
    'origin_country': 'Mexico',
    'mode': 'truck',
    'fta_preference': 'preference_claimed',
    'documents': [
        {'doc_type': 'certificate_of_origin', 'status': 'incomplete'},
        {'doc_type': 'commercial_invoice', 'status': 'incomplete'},
        {'doc_type': 'truck_manifest', 'status': 'on_file'},
        {'doc_type': 'entry_summary', 'status': 'on_file'},
        {'doc_type': 'bill_of_lading', 'status': 'not_received'},
    ],
}


def make_input(f):
    lines = ['Ref: %s   Importer of record: %s' % (f['shipment_ref'], f['importer']),
             'Seller: %s (%s). Mode: %s.' % (f['supplier'], f['origin_country'], f['mode']),
             'FTA preference: %s' % ('yes' if f['fta_preference'] == 'preference_claimed' else 'no'),
             'Checklist:']
    for d in f['documents']:
        lines.append('- %s: %s' % (LABELS[d['doc_type']], STATUS[d['status']]))
    return chr(10).join(lines)


def make_case(f):
    return {'input': make_input(f), 'expected': answer_mod.answer(f)}


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.case = make_case(FACTS)
        self.case2 = make_case(FACTS2)
        self.good = json.dumps(self.case['expected'])

    def test_answer_values(self):
        exp = self.case['expected']
        actions = [d['action'] for d in exp['documents']]
        self.assertEqual(actions, ['already_on_file', 'request_from_seller', 'not_required',
                                   'request_from_carrier', 'compile', 'compile', 'not_required'])
        self.assertEqual(exp['request_count'], 2)
        self.assertEqual(exp['compile_count'], 2)
        exp2 = self.case2['expected']
        self.assertEqual([d['action'] for d in exp2['documents']],
                         ['request_from_seller', 'request_from_seller', 'already_on_file',
                          'already_on_file', 'not_required'])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(self.case['input'], self.good), [])
        good2 = json.dumps(self.case2['expected'])
        self.assertEqual(check.check_grade(self.case2, good2), [])

    def test_fenced_passes(self):
        fenced = '```json' + chr(10) + self.good + chr(10) + '```'
        self.assertEqual(check.check_grade(self.case, fenced), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' extra'))

    def test_dropped_field_fails(self):
        d = json.loads(self.good)
        del d['compile_count']
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_text_field_x_fails(self):
        d = json.loads(self.good)
        d['shipment_ref'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_importer_case_changed_fails(self):
        d = json.loads(self.good)
        d['importer'] = 'harbor supply co'
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_type_fails(self):
        d = json.loads(self.good)
        d['request_count'] = '2'
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))
        d['request_count'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_action_fails(self):
        d = json.loads(self.good)
        d['documents'][2]['action'] = 'request_from_seller'
        d['request_count'] = 3
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_wrong_count_fails(self):
        d = json.loads(self.good)
        d['compile_count'] = 3
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_reordered_rows_fail(self):
        d = json.loads(self.good)
        d['documents'].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_dropped_row_fails(self):
        d = json.loads(self.good)
        d['documents'].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))

    def test_one_char_change_fails(self):
        bad = self.good.replace('SHP-48213', 'SHP-48214')
        self.assertTrue(check.check_grade(self.case, bad))

    def test_unknown_key_fails(self):
        d = json.loads(self.good)
        d['note'] = 'hello'
        self.assertTrue(check.check_grade(self.case, json.dumps(d)))


if __name__ == '__main__':
    unittest.main()
