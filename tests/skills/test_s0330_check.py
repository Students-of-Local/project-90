import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'skills' / 's0330' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0330_' + name, ROOT / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'ticket_id': 'BIO-2291',
    'table_name': 'sample_registry',
    'language': 'python',
    'engine': 'postgresql',
    'schema_columns': [
        {'name': 'sample_id', 'data_type': 'text'},
        {'name': 'collected_on', 'data_type': 'date'},
        {'name': 'site', 'data_type': 'text'},
        {'name': 'read_count', 'data_type': 'integer'},
    ],
    'request_kind': 'distinct_list',
    'select_columns': [{'name': 'site'}, {'name': 'collected_on'}],
    'conditions': [
        {'column': 'read_count', 'operator': 'at_least', 'value': '5000'},
        {'column': 'site', 'operator': 'not_equals', 'value': 'Harbor Genomics Core'},
    ],
    'join_mode': 'all',
    'sort_column': 'collected_on',
    'sort_direction': 'asc',
    'page_size': 200,
    'start_page': 3,
    'page_count': 2,
    'output_format': 'csv',
}

INPUT = (
    'Ticket: BIO-2291 | Genomics Core data request\n'
    'Please write a Python script for our PostgreSQL server (table sample_registry).\n'
    'Table columns: sample_id VARCHAR; collected_on DATE; site VARCHAR; read_count INTEGER\n'
    'We need the unique values of: site, collected_on.\n'
    'Keep rows where all of the following hold:\n'
    ' - read_count is at least 5000\n'
    ' - site is not Harbor Genomics Core\n'
    'Sort by collected_on, oldest first. Write the result as CSV.\n'
    'Paging: page size 200 rows; start at page 3; fetch 2 pages.\n'
)


class S0330Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        self.assertEqual(self.expected['row_limit'], 400)
        self.assertEqual(self.expected['row_offset'], 400)
        self.assertEqual(self.expected['placeholder'], 'percent_s')
        self.assertEqual(self.expected['conditions'][0]['value_kind'], 'number')
        self.assertEqual(self.expected['conditions'][1]['value_kind'], 'text')
        self.assertEqual(self.expected['join_word'], 'and')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        fenced = '```json\n' + self.good + '\n```'
        self.assertEqual(check.check_grade(self.case, fenced), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade_(self.case, ''))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade_(self.case, self.good + ' x'))

    def test_dropped_key_fails(self):
        bad = dict(self.expected)
        del bad['row_limit']
        self.assertTrue(check_grade_(self.case, json.dumps(bad)))

    def test_first_text_field_x_fails(self):
        bad = dict(self.expected)
        bad['ticket_id'] = 'x'
        self.assertTrue(check_grade_(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(self.expected)
        bad['row_limit'] = '400'
        self.assertTrue(check_grade_(self.case, json.dumps(bad)))
        bad2 = dict(self.expected)
        bad2['row_offset'] = True
        self.assertTrue(check_grade_(self.case, json.dumps(bad2)))

    def test_wrong_operator_fails(self):
        bad = json.loads(self.good)
        bad['conditions'][0]['operator'] = 'greater_than'
        self.assertTrue(check_grade_(self.case, json.dumps(bad)))

    def test_wrong_kind_fails(self):
        bad = json.loads(self.good)
        bad['conditions'][0]['value_kind'] = 'text'
        self.assertTrue(check_grade_(self.case, json.dumps(bad)))

    def test_wrong_offset_fails(self):
        bad = json.loads(self.good)
        bad['row_offset'] = 200
        self.assertTrue(check_grade_(self.case, json.dumps(bad)))

    def test_case_changed_value_fails(self):
        bad = json.loads(self.good)
        bad['conditions'][1]['value'] = 'harbor genomics core'
        self.assertTrue(check_grade_(self.case, json.dumps(bad)))

    def test_reordered_columns_fail(self):
        bad = json.loads(self.good)
        bad['select_columns'].reverse()
        self.assertTrue(check_grade_(self.case, json.dumps(bad)))

    def test_placeholder_runtime_fix(self):
        bad = json.loads(self.good)
        bad['placeholder'] = 'inline_literal'
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = self.good.replace('5000', '5001')
        self.assertTrue(check_grade_(self.case, bad))


def check_grade_(case, out):
    return check.check_grade(case, out)


if __name__ == '__main__':
    unittest.main()
