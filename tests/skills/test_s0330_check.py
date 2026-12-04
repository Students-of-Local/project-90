import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0330' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
answer_mod = _load('answer')

INPUT = (
    'Schema:\n'
    '  TABLE samples (sample_id TEXT PRIMARY KEY, sample_type TEXT, read_count INTEGER, run_date TEXT)\n'
    'Request (Harbor Genomics Core): Send a SQL script. List sample_id and read_count of unique rows '
    'where the sample meets any of the following: sample_type is exactly Whole Blood, or read_count '
    'at least 1000000. Highest first by read_count, first 5 only.\n'
)

FACTS = {
    'script_language': 'sql',
    'duplicates': 'remove',
    'from_table': 'samples',
    'select_columns': [
        {'table': 'samples', 'column': 'sample_id', 'function': 'none'},
        {'table': 'samples', 'column': 'read_count', 'function': 'none'},
    ],
    'joins': [],
    'filter_logic': 'any_condition',
    'filters': [
        {'table': 'samples', 'column': 'sample_type', 'comparison': 'equals', 'value': 'Whole Blood'},
        {'table': 'samples', 'column': 'read_count', 'comparison': 'at_least', 'value': '1000000'},
    ],
    'order_by': [{'table': 'samples', 'column': 'read_count', 'direction': 'descending'}],
    'row_limit': [5],
}


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_answer_values(self):
        self.assertEqual(self.expected['filters'][1]['operator'], '>=')
        self.assertEqual(self.expected['filters'][1]['value_type'], 'number')
        self.assertEqual(self.expected['filter_logic'], 'OR')
        self.assertTrue(self.expected['distinct'])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ''))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' extra'))

    def test_dropped_field(self):
        bad = dict(self.expected)
        del bad['row_limit']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = json.loads(self.good)
        bad['script_language'] = 'x'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_operator(self):
        bad = json.loads(self.good)
        bad['filters'][1]['operator'] = '>'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type(self):
        bad = json.loads(self.good)
        bad['distinct'] = 'true'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad['row_limit'] = ['5']
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_case_changed(self):
        bad = json.loads(self.good)
        bad['filters'][0]['value'] = 'Whole blood'
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_group_by_rule(self):
        facts = json.loads(json.dumps(FACTS))
        facts['select_columns'][1]['function'] = 'average'
        exp = answer_mod.answer(facts)
        self.assertTrue(exp['select'][0]['group_by'])
        self.assertFalse(exp['select'][1]['group_by'])
        case = {'input': INPUT, 'expected': exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])
        bad = json.loads(json.dumps(exp))
        bad['select'][0]['group_by'] = False
        self.assertTrue(check.check_grade(case, json.dumps(bad)))

    def test_whole_float_limit(self):
        out = json.loads(self.good)
        out['row_limit'] = [5.0]
        self.assertEqual(check.check_grade(self.case, json.dumps(out)), [])
        out['row_limit'] = [5.4]
        self.assertTrue(check.check_grade(self.case, json.dumps(out)))


if __name__ == '__main__':
    unittest.main()
