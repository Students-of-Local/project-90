import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0274' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'valid_min': 0,
    'valid_max': 60,
    'missing_code': -9,
    'fill_value': 40,
    'populations': [{'region': 'east', 'population': 1200}, {'region': 'north', 'population': 900}],
    'records': [
        {'record_id': 'HS-01', 'region': 'north', 'value': 38},
        {'record_id': 'HS-02', 'region': 'east', 'value': -9},
        {'record_id': 'HS-03', 'region': 'north', 'value': 72},
        {'record_id': 'HS-04', 'region': 'east', 'value': 45},
        {'record_id': 'HS-02', 'region': 'east', 'value': 41},
        {'record_id': 'HS-05', 'region': 'north', 'value': 30},
    ],
}
INPUT = (
    'Harbor Supply Co staff hours survey, raw export\n'
    'Codebook: valid 0 to 60. Code -9 means no answer; replace with 40.\n'
    'Population by region: East 1,200; North 900.\n'
    'id,region,hours\nHS-01,North,38\nHS-02,East,-9\nHS-03,North,72\n'
    'HS-04,East,45\nHS-02,East,41\nHS-05,North,30\n'
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        r = self.expected['records']
        self.assertEqual([x['status'] for x in r], ['ok', 'missing', 'out_of_range', 'ok', 'duplicate', 'ok'])
        self.assertEqual([x['sort_position'] for x in r], [4, 1, 5, 2, 3, 6])
        self.assertEqual([x['adjusted_value'] for x in r], [38, 40, 60, 45, 0, 30])
        self.assertEqual([x['weight'] for x in r], [300.0, 600.0, 300.0, 600.0, 0.0, 300.0])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_int_float_whole_ok(self):
        o = copy.deepcopy(self.expected)
        o['records'][0]['adjusted_value'] = 38.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])

    def test_bad_outputs_fail(self):
        bads = []
        o = copy.deepcopy(self.expected)
        o['records'][0]['weight'] = 301.0
        bads.append(json.dumps(o))
        o = copy.deepcopy(self.expected)
        o['records'][2]['status'] = 'ok'
        bads.append(json.dumps(o))
        o = copy.deepcopy(self.expected)
        del o['records'][1]['status']
        bads.append(json.dumps(o))
        o = copy.deepcopy(self.expected)
        o['records'][0]['record_id'] = 'x'
        bads.append(json.dumps(o))
        o = copy.deepcopy(self.expected)
        o['records'][0]['sort_position'] = '4'
        bads.append(json.dumps(o))
        o = copy.deepcopy(self.expected)
        o['records'][3]['adjusted_value'] = 46
        bads.append(json.dumps(o))
        o = copy.deepcopy(self.expected)
        o['records'] = o['records'][:-1]
        bads.append(json.dumps(o))
        bads.append(self.good + ' extra')
        bads.append('')
        bads.append('{}')
        for b in bads:
            self.assertTrue(check.check_grade(self.case, b), b)

    def test_runtime_catches_duplicate_mistake(self):
        o = copy.deepcopy(self.expected)
        o['records'][4]['status'] = 'ok'
        self.assertTrue(check.check_runtime(INPUT, json.dumps(o)))

    def test_rounding(self):
        facts = {
            'valid_min': 1, 'valid_max': 12, 'missing_code': 99, 'fill_value': 6,
            'populations': [{'region': 'south', 'population': 48200}, {'region': 'west', 'population': 15750}],
            'records': [
                {'record_id': 'Q7-311', 'region': 'south', 'value': 99},
                {'record_id': 'Q7-312', 'region': 'south', 'value': 0},
                {'record_id': 'Q7-314', 'region': 'south', 'value': 9},
                {'record_id': 'Q7-310', 'region': 'west', 'value': 5},
                {'record_id': 'Q7-310', 'region': 'west', 'value': 5},
            ],
        }
        r = ans.answer(facts)['records']
        self.assertEqual(r[0]['weight'], 16066.67)
        self.assertEqual(r[1]['adjusted_value'], 1)
        self.assertEqual(r[3]['weight'], 15750.0)
        self.assertEqual(r[4]['weight'], 0.0)


if __name__ == '__main__':
    unittest.main()
