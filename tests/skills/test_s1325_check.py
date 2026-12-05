import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's1325' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = _load('check')
answer_mod = _load('answer')

FACTS = {
    'site': 'Marlow Street Exchange',
    'records': [
        {'asset_tag': 'AT-40817', 'db_serial': 'SN-7731-A', 'db_port': 'Shelf 2/Slot 4', 'db_status': 'active',
         'field_serial': 'SN-7731-A', 'field_port': 'Shelf 2/Slot 4', 'field_status': 'active'},
        {'asset_tag': 'AT-40818', 'db_serial': 'SN-7732-A', 'db_port': 'Shelf 2/Slot 5', 'db_status': 'spare',
         'field_serial': 'SN-7732-A', 'field_port': 'Shelf 2/Slot 6', 'field_status': 'spare'},
        {'asset_tag': 'AT-40819', 'db_serial': 'SN-8800-C', 'db_port': 'Shelf 3/Slot 1', 'db_status': 'active',
         'field_serial': 'SN-8080-C', 'field_port': 'Shelf 3/Slot 3', 'field_status': 'active'},
        {'asset_tag': 'AT-40820', 'db_serial': 'SN-5150-B', 'db_port': 'Shelf 3/Slot 2', 'db_status': 'retired',
         'field_serial': '-', 'field_port': '-', 'field_status': 'not_seen'},
        {'asset_tag': 'AT-40821', 'db_serial': 'SN-1000-D', 'db_port': 'Shelf 4/Slot 1', 'db_status': 'active',
         'field_serial': 'SN-1000-D', 'field_port': 'Shelf 4/Slot 1', 'field_status': 'spare'},
    ],
}
INPUT = (
    'Site: Marlow Street Exchange\n'
    'AT-40817 AT-40818 AT-40819 AT-40820 AT-40821\n'
)
EXPECTED = answer_mod.answer(FACTS)
CASE = {'input': INPUT, 'expected': EXPECTED}


class T(unittest.TestCase):
    def test_expected_values(self):
        v = [r['verdict'] for r in EXPECTED['results']]
        self.assertEqual(v, ['verified', 'port_mismatch', 'multiple_mismatch', 'not_found', 'status_mismatch'])
        self.assertEqual(EXPECTED['mismatch_count'], 4)
        self.assertEqual(EXPECTED['overall'], 'corrections_needed')

    def test_valid_passes(self):
        self.assertEqual(checker.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(checker.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(checker.check_grade(CASE, '```json\n' + json.dumps(EXPECTED) + '\n```'), [])

    def test_empty_fails(self):
        self.assertTrue(checker.check_grade(CASE, ''))

    def test_junk_fails(self):
        self.assertTrue(checker.check_grade(CASE, json.dumps(EXPECTED) + ' extra'))

    def test_wrong_verdict_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['results'][1]['verdict'] = 'serial_mismatch'
        self.assertTrue(checker.check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['mismatch_count'] = 3
        self.assertTrue(checker.check_grade(CASE, json.dumps(bad)))
        self.assertTrue(checker.check_runtime(INPUT, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['mismatch_count'] = '4'
        self.assertTrue(checker.check_grade(CASE, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad['overall']
        self.assertTrue(checker.check_grade(CASE, json.dumps(bad)))

    def test_site_changed_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['site'] = 'x'
        self.assertTrue(checker.check_grade(CASE, json.dumps(bad)))

    def test_tag_char_changed_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['results'][0]['asset_tag'] = 'AT-40816'
        self.assertTrue(checker.check_grade(CASE, json.dumps(bad)))

    def test_runtime_does_not_leak(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['results'][1]['verdict'] = 'verified'
        fixes = checker.check_runtime(INPUT, json.dumps(bad))
        for f in fixes:
            for r in EXPECTED['results']:
                self.assertNotIn('port_mismatch', f)

    def test_dropped_result_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad['results'].pop()
        self.assertTrue(checker.check_grade(CASE, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
