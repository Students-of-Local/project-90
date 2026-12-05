import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'skills' / 's0533' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0533_' + name, BASE / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

INPUT = '''Report: Kidney Panel Batch 7. Platform: microarray (probe set level).
Methods: features kept when |log2FC| >= 1.00 and adjusted p <= 0.05.
feature  ctrl_log2  trt_log2  adj_p   detection
TP53     6.10       7.35      0.0120  present
CDKN1A   8.40       7.20      0.0300  present
GAPDH    5.00       5.40      0.0010  present
MYC      9.00       10.50     0.2000  present
ACTB     4.10       6.30      0.0010  absent
'''

FACTS = {
    'dataset_id': 'Kidney Panel Batch 7',
    'assay': 'microarray',
    'min_abs_log2fc': 1.0,
    'max_adj_p': 0.05,
    'features': [
        {'feature_id': 'TP53', 'log2_control': 6.1, 'log2_treated': 7.35, 'adj_p': 0.012, 'call': 'present'},
        {'feature_id': 'CDKN1A', 'log2_control': 8.4, 'log2_treated': 7.2, 'adj_p': 0.03, 'call': 'present'},
        {'feature_id': 'GAPDH', 'log2_control': 5.0, 'log2_treated': 5.4, 'adj_p': 0.001, 'call': 'present'},
        {'feature_id': 'MYC', 'log2_control': 9.0, 'log2_treated': 10.5, 'adj_p': 0.2, 'call': 'present'},
        {'feature_id': 'ACTB', 'log2_control': 4.1, 'log2_treated': 6.3, 'adj_p': 0.001, 'call': 'absent'},
    ],
}


class TestS0533(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([f['result'] for f in e['features']],
                         ['up', 'down', 'not_significant', 'not_significant', 'excluded'])
        self.assertEqual([e['up_count'], e['down_count'], e['not_significant_count'], e['excluded_count']],
                         [1, 1, 2, 1])
        self.assertAlmostEqual(e['features'][1]['log2fc'], -1.2)

    def test_valid_passes(self):
        out = json.dumps(self.expected)
        self.assertEqual(check.check_grade(self.case, out), [])
        self.assertEqual(check.check_runtime(INPUT, out), [])

    def test_equal_to_cutoff(self):
        facts = json.loads(json.dumps(FACTS))
        facts['features'] = [{'feature_id': 'A1', 'log2_control': 5.0, 'log2_treated': 6.0, 'adj_p': 0.05, 'call': 'present'},
                             {'feature_id': 'A2', 'log2_control': 6.0, 'log2_treated': 5.0, 'adj_p': 0.05, 'call': 'present'}]
        e = ans.answer(facts)
        self.assertEqual([f['result'] for f in e['features']], ['up', 'down'])

    def test_bad_outputs_fail(self):
        good = self.expected
        bads = []
        for k in list(good.keys()):
            d = json.loads(json.dumps(good))
            del d[k]
            bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d['dataset_id'] = 'x'; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d['dataset_id'] = 'kidney panel batch 7'; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d['up_count'] = '1'; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d['features'][0]['log2fc'] = 1.24; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d['features'][0]['result'] = 'down'; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d['features'][3]['result'] = 'up'; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d['features'] = d['features'][:-1]; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d['features'][0]['feature_id'] = 'TP5'; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d['extra'] = 1; bads.append(json.dumps(d))
        bads.append(json.dumps(good) + ' junk')
        bads.append('```json\n' + json.dumps(good) + '\n```')
        bads.append('')
        for b in bads:
            self.assertTrue(check.check_grade(self.case, b), b[:80])

    def test_runtime_flags_inconsistent_counts(self):
        d = json.loads(json.dumps(self.expected))
        d['up_count'] = 3
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))


if __name__ == '__main__':
    unittest.main()
