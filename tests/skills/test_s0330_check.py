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
ans = _load('answer')

INPUT = (
    'Ticket 4412: PostgreSQL warehouse, Python script. How many variant calls per gene in the '
    'Lung Atlas Pilot cohort with read depth at least 30? Biggest count first. Max rows (0 = unlimited): 25 '
    'CREATE TABLE samples (sample_id INTEGER, cohort_name VARCHAR(40)); '
    'CREATE TABLE variant_calls (call_id INTEGER, sample_id INTEGER, gene_symbol VARCHAR(20), read_depth INTEGER);'
)

FACTS = {
    'dialect': 'postgresql',
    'deliverable': 'python_script',
    'main_table': 'variant_calls',
    'row_limit': 25,
    'joins': [{'table': 'samples', 'main_column': 'sample_id', 'other_column': 'sample_id',
               'join_rule': 'matching_only'}],
    'select_items': [
        {'table': 'variant_calls', 'column': 'gene_symbol', 'aggregate': 'none', 'sort_direction': 'none'},
        {'table': 'variant_calls', 'column': 'call_id', 'aggregate': 'count', 'sort_direction': 'descending'},
    ],
    'filters': [
        {'table': 'samples', 'column': 'cohort_name', 'operator': 'equals', 'column_type': 'text',
         'value': 'Lung Atlas Pilot'},
        {'table': 'variant_calls', 'column': 'read_depth', 'operator': 'at_least', 'column_type': 'integer',
         'value': '30'},
    ],
}


class S0330Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, '```json\n' + self.good + '\n```'), [])

    def test_answer_values(self):
        self.assertEqual(self.expected['driver'], 'psycopg2')
        self.assertEqual(self.expected['bind_style'], 'percent_s')
        self.assertEqual(self.expected['limit_style'], 'limit')
        self.assertTrue(self.expected['has_group_by'])
        self.assertTrue(self.expected['select'][0]['in_group_by'])
        self.assertFalse(self.expected['select'][1]['in_group_by'])
        self.assertEqual(self.expected['joins'][0]['join_type'], 'inner')
        facts = dict(FACTS, dialect='oracle', deliverable='shell_script')
        out = ans.answer(facts)
        self.assertEqual(out['driver'], 'sqlplus')
        self.assertEqual(out['limit_style'], 'fetch_first')
        self.assertEqual(out['filters'][1]['value_handling'], 'bare_literal')
        self.assertEqual(out['filters'][0]['value_handling'], 'quoted_literal')

    def _bad(self, mutate):
        obj = json.loads(self.good)
        mutate(obj)
        self.assertTrue(check.check_grade(self.case, json.dumps(obj)))

    def test_dropped_field(self):
        self._bad(lambda o: o.pop('filters'))

    def test_first_text_x(self):
        self._bad(lambda o: o.__setitem__('driver', 'x'))

    def test_wrong_type_limit(self):
        self._bad(lambda o: o.__setitem__('row_limit', '25'))

    def test_wrong_type_bool(self):
        self._bad(lambda o: o.__setitem__('has_group_by', 'true'))

    def test_one_char_value(self):
        self._bad(lambda o: o['filters'][0].__setitem__('value', 'Lung Atlas Pilo'))

    def test_wrong_join_type(self):
        self._bad(lambda o: o['joins'][0].__setitem__('join_type', 'left'))

    def test_wrong_operator(self):
        self._bad(lambda o: o['filters'][1].__setitem__('operator', 'greater_than'))

    def test_wrong_sort(self):
        self._bad(lambda o: o['select'][1].__setitem__('sort_direction', 'ascending'))

    def test_extra_key(self):
        self._bad(lambda o: o.__setitem__('note', 'hi'))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + ' extra'))

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ''))
        self.assertTrue(check.check_runtime(INPUT, '   '))

    def test_runtime_consistency(self):
        obj = json.loads(self.good)
        obj['has_group_by'] = False
        self.assertTrue(check.check_runtime(INPUT, json.dumps(obj)))


if __name__ == '__main__':
    unittest.main()
