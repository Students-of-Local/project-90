import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0794' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0794_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'accession': 'ACC-204417',
    'procedure': 'CT-guided right lower lobe biopsy',
    'operator': 'Dr. Elena Voss',
    'guidance': 'ct',
    'contrast_injections_ml': [40, 25],
    'fluoro_run_seconds': [12, 9],
    'specimen_labels': ['A - core 1', 'B - core 2', 'C - core 3'],
    'lesion_size_mm': 14,
    'impression': 'suspicious',
    'technical_result': 'successful',
    'complication': 'minor',
    'disposition': 'observation',
}
INPUT = (
    'IR PROCEDURE LOG Accession: ACC-204417\n'
    'Procedure: CT-guided right lower lobe biopsy Operator: Dr. Elena Voss\n'
    'Guidance: CT guidance. Contrast: 40 mL; 25 mL. Saline flush 20 mL.\n'
    'Fluoro: 12 s, 9 s. Specimens: A - core 1; B - core 2; C - core 3\n'
    'Lesion 14 mm. Impression: suspicious for malignancy.\n'
    'Technically successful. Minor complication. Held for observation.\n'
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        self.assertEqual(self.expected['contrast_total_ml'], 65)
        self.assertEqual(self.expected['fluoro_total_seconds'], 21)
        self.assertEqual(self.expected['specimens_collected'], 3)
        self.assertEqual(self.expected['lesion_size_category'], '10_to_30mm')
        self.assertEqual(self.expected['notify_referrer'], 'yes')

    def test_size_edges(self):
        for size, cat in [(9, 'under_10mm'), (10, '10_to_30mm'), (30, '10_to_30mm'), (31, 'over_30mm')]:
            f = dict(FACTS, lesion_size_mm=size)
            self.assertEqual(ans.answer(f)['lesion_size_category'], cat)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, '```json\n' + self.good + '\n```'), [])

    def test_whole_float_passes(self):
        o = dict(self.expected)
        o['contrast_total_ml'] = 65.0
        self.assertEqual(check.check_grade(self.case, json.dumps(o)), [])

    def test_dropped_field(self):
        o = dict(self.expected)
        del o['complication']
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_first_text_x(self):
        o = dict(self.expected)
        o['accession'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_type_changes(self):
        o = dict(self.expected)
        o['specimens_collected'] = '3'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = dict(self.expected)
        o['specimens_collected'] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = dict(self.expected)
        o['contrast_total_ml'] = 65.4
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_one_char_change(self):
        o = dict(self.expected)
        o['operator'] = 'Dr. Elena Vosx'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = dict(self.expected)
        o['fluoro_total_seconds'] = 22
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_junk_and_empty(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' extra'))
        self.assertTrue(check.check_grade(self.case, ''))
        self.assertTrue(check.check_grade(self.case, '{}'))

    def test_wrong_enum_and_extra_key(self):
        o = dict(self.expected)
        o['interpretation'] = 'malignant'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))
        o = dict(self.expected)
        o['note'] = 'hi'
        self.assertTrue(check.check_grade(self.case, json.dumps(o)))

    def test_notify_rule_runtime(self):
        o = dict(self.expected)
        o['notify_referrer'] = 'no'
        self.assertTrue(check.check_runtime(INPUT, json.dumps(o)))

    def test_copy_case_runtime(self):
        o = dict(self.expected)
        o['operator'] = 'dr. elena voss'
        self.assertTrue(check.check_runtime(INPUT, json.dumps(o)))


if __name__ == '__main__':
    unittest.main()
