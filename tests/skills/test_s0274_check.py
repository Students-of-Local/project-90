import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0274' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0274_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS = {
    'valid_min': 500,
    'valid_max': 20000,
    'missing_code': -9,
    'strata': [{'name': 'Harbor District', 'population': 1200}, {'name': 'Upland', 'population': 800}],
    'records': [
        {'record_id': 'R-101', 'stratum': 'Harbor District', 'raw_value': 3200, 'unit': 'dollars'},
        {'record_id': 'R-102', 'stratum': 'Harbor District', 'raw_value': 4, 'unit': 'thousands'},
        {'record_id': 'R-103', 'stratum': 'Upland', 'raw_value': -9, 'unit': 'dollars'},
        {'record_id': 'R-101', 'stratum': 'Upland', 'raw_value': 2500, 'unit': 'dollars'},
        {'record_id': 'R-104', 'stratum': 'Upland', 'raw_value': 90, 'unit': 'thousands'},
        {'record_id': 'R-105', 'stratum': 'Upland', 'raw_value': 2800, 'unit': 'dollars'},
        {'record_id': 'R-106', 'stratum': 'Harbor District', 'raw_value': 300, 'unit': 'dollars'},
    ],
}
TEXT = (
    'Codebook: valid 500 to 20,000 dollars; missing code -9. Population: Harbor District 1,200; Upland 800.\n'
    'R-101, Harbor District, 3200, dollars\nR-102, Harbor District, 4, thousands\n'
    'R-103, Upland, -9, dollars\nR-101, Upland, 2500, dollars\nR-104, Upland, 90, thousands\n'
    'R-105, Upland, 2800, dollars\nR-106, Harbor District, 300, dollars\n'
)


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {'input': TEXT, 'expected': self.exp}

    def run_bad(self, obj):
        return check_grade(self.case, json.dumps(obj))

    def test_expected_values(self):
        e = self.exp
        self.assertEqual([r['status'] for r in e['records']],
                         ['keep', 'keep', 'missing', 'duplicate', 'out_of_range', 'keep', 'out_of_range'])
        self.assertEqual(e['weighted_grand_total'], 6560000)
        self.assertEqual(e['kept_total'], 3)

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, json.dumps(self.exp)), [])
        self.assertEqual(check_runtime(TEXT, json.dumps(self.exp)), [])

    def test_fenced_passes(self):
        self.assertEqual(check_grade(self.case, '```json\n' + json.dumps(self.exp) + '\n```'), [])

    def test_whole_float_passes(self):
        o = copy.deepcopy(self.exp)
        o['kept_total'] = 3.0
        self.assertEqual(self.run_bad(o), [])

    def test_empty_and_junk(self):
        self.assertTrue(check_grade(self.case, ''))
        self.assertTrue(check_grade(self.case, json.dumps(self.exp) + ' x'))
        self.assertTrue(check_grade(self.case, 'not json'))

    def test_wrong_status(self):
        o = copy.deepcopy(self.exp)
        o['records'][3]['status'] = 'keep'
        self.assertTrue(self.run_bad(o))

    def test_wrong_weight(self):
        o = copy.deepcopy(self.exp)
        o['strata'][0]['weight'] = 600.01
        self.assertTrue(self.run_bad(o))

    def test_dropped_field(self):
        o = copy.deepcopy(self.exp)
        del o['kept_total']
        self.assertTrue(self.run_bad(o))

    def test_text_changed(self):
        o = copy.deepcopy(self.exp)
        o['records'][0]['record_id'] = 'x'
        self.assertTrue(self.run_bad(o))
        o = copy.deepcopy(self.exp)
        o['strata'][1]['stratum'] = 'Upland '
        self.assertTrue(self.run_bad(o))

    def test_wrong_type(self):
        o = copy.deepcopy(self.exp)
        o['kept_total'] = '3'
        self.assertTrue(self.run_bad(o))
        o = copy.deepcopy(self.exp)
        o['records'][0]['adjusted_value'] = True
        self.assertTrue(self.run_bad(o))

    def test_wrong_total(self):
        o = copy.deepcopy(self.exp)
        o['weighted_grand_total'] += 1
        self.assertTrue(self.run_bad(o))

    def test_runtime_does_not_leak_numbers(self):
        o = copy.deepcopy(self.exp)
        o['strata'][0]['weighted_total'] = 5
        fixes = check_runtime(TEXT, json.dumps(o))
        self.assertTrue(fixes)
        for f in fixes:
            self.assertNotIn('4320000', f)

    def test_facts_examples_run(self):
        for f in json.loads((ROOT.parent / 'manifest.json').read_text())['facts_examples']:
            out = ans.answer(f)
            self.assertEqual(len(out['records']), len(f['records']))


if __name__ == '__main__':
    unittest.main()
