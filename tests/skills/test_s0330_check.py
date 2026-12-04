import copy
import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'skills' / 's0330' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load('check')
ans = _load('answer')

FACTS = {
    'database': 'Harbor Genomics DB',
    'table': 'gene_expression',
    'script_language': 'python',
    'aggregate': 'none',
    'comparison': 'equal',
    'filter_value': 'liver',
    'sort_direction': 'descending',
    'columns': [
        {'name': 'gene_symbol', 'data_type': 'text', 'role': 'return'},
        {'name': 'tissue', 'data_type': 'text', 'role': 'filter'},
        {'name': 'fold_change', 'data_type': 'real', 'role': 'sort'},
        {'name': 'p_value', 'data_type': 'real', 'role': 'unused'},
    ],
}
INPUT = (
    'Database: Harbor Genomics DB (SQLite)\nTable: gene_expression\n'
    'Schema: gene_symbol TEXT; tissue TEXT; fold_change REAL; p_value REAL\n'
    'Request: Python script. List each row. Report gene_symbol, only rows where tissue is exactly liver. '
    'Sort by fold_change, largest first. p_value not needed.'
)


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.exp}
        self.good = json.dumps(self.exp)

    def test_answer_values(self):
        self.assertEqual(self.exp['comparison'], '=')
        self.assertEqual(self.exp['columns'][1]['literal'], 'quoted')
        self.assertEqual(self.exp['sort_order'], 'DESC')

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_bad_outputs_fail(self):
        bad = []
        o = copy.deepcopy(self.exp)
        del o['table']
        bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp)
        o['database'] = 'x'
        bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp)
        o['columns'][1]['literal'] = 'bare'
        bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp)
        o['columns'][3]['clause'] = 'select'
        bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp)
        o['comparison'] = '>='
        bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp)
        o['columns'] = o['columns'][:-1]
        bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp)
        o['sort_order'] = 5
        bad.append(json.dumps(o))
        bad.append(self.good + ' extra')
        bad.append('```json\n' + self.good + '\n```')
        bad.append('')
        for b in bad:
            self.assertTrue(check.check_grade(self.case, b))

    def test_runtime_fix_text(self):
        o = copy.deepcopy(self.exp)
        o['filter_value'] = 'kidney'
        fixes = check.check_runtime(INPUT, json.dumps(o))
        self.assertTrue(fixes and fixes[0].startswith('FIX:'))


if __name__ == '__main__':
    unittest.main()
