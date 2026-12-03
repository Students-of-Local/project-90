import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / 'skills' / 's0311' / 'scripts'


def _load(name):
    spec = importlib.util.spec_from_file_location('s0311_' + name, SCRIPTS / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load('check')
ANSWER = _load('answer')

INPUT = """HARBOR SUPPLY CO - warehouse load design notes
Subject area: Order Management

1. Source columns (table.column | type | key | null rule)
orders.order_id | INTEGER | primary key | NOT NULL
orders.customer_id | INTEGER | foreign key | NOT NULL
orders.order_date | DATE | no key | NOT NULL
customers.customer_id | INTEGER | primary key | NOT NULL
customers.region_name | VARCHAR(40) | no key | NULLABLE

2. Foreign keys (child.column -> parent, index, null rule)
orders.customer_id -> customers, plain index, NOT NULL

3. Process name: Order Fulfilment
Step | Owner | Type | Next
Order received | Order Desk | start event | Check stock
Check stock | Warehouse Team | decision gateway | Pick items
Pick items | Warehouse Team | task | Ship order
Ship order | Dispatch | task | Order closed
Order closed | Dispatch | end event | none
"""

FACTS = {
    'subject_area': 'Order Management',
    'process_name': 'Order Fulfilment',
    'columns': [
        {'table_name': 'orders', 'column_name': 'order_id', 'sql_type': 'integer', 'key_role': 'primary', 'nullability': 'not_null'},
        {'table_name': 'orders', 'column_name': 'customer_id', 'sql_type': 'integer', 'key_role': 'foreign', 'nullability': 'not_null'},
        {'table_name': 'orders', 'column_name': 'order_date', 'sql_type': 'date', 'key_role': 'none', 'nullability': 'not_null'},
        {'table_name': 'customers', 'column_name': 'customer_id', 'sql_type': 'integer', 'key_role': 'primary', 'nullability': 'not_null'},
        {'table_name': 'customers', 'column_name': 'region_name', 'sql_type': 'varchar', 'key_role': 'none', 'nullability': 'nullable'},
    ],
    'relationships': [
        {'child_table': 'orders', 'parent_table': 'customers', 'fk_column': 'customer_id', 'fk_nullability': 'not_null', 'uniqueness': 'plain'},
    ],
    'steps': [
        {'step_name': 'Order received', 'owner': 'Order Desk', 'step_kind': 'start', 'next_step': 'Check stock'},
        {'step_name': 'Check stock', 'owner': 'Warehouse Team', 'step_kind': 'decision', 'next_step': 'Pick items'},
        {'step_name': 'Pick items', 'owner': 'Warehouse Team', 'step_kind': 'task', 'next_step': 'Ship order'},
        {'step_name': 'Ship order', 'owner': 'Dispatch', 'step_kind': 'task', 'next_step': 'Order closed'},
        {'step_name': 'Order closed', 'owner': 'Dispatch', 'step_kind': 'end', 'next_step': 'none'},
    ],
}


class S0311Check(unittest.TestCase):
    def setUp(self):
        self.expected = ANSWER.answer(FACTS)
        self.case = {'input': INPUT, 'expected': self.expected}

    def run_grade(self, obj):
        return CHECK.check_grade(self.case, json.dumps(obj))

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e['er_relationships'][0]['mermaid_symbol'], '||--o{')
        self.assertEqual([s['handoff'] for s in e['process_flow']], ['no', 'yes', 'no', 'yes', 'no'])
        self.assertEqual(e['decision_count'], 1)
        self.assertEqual(e['column_metadata'][4]['data_category'], 'text')

    def test_valid_passes(self):
        self.assertEqual(self.run_grade(self.expected), [])
        self.assertEqual(CHECK.check_runtime(INPUT, json.dumps(self.expected)), [])

    def test_fenced_valid_passes(self):
        out = '```json' + chr(10) + json.dumps(self.expected) + chr(10) + '```'
        self.assertEqual(CHECK.check_grade(self.case, out), [])

    def test_empty_fails(self):
        self.assertTrue(CHECK.check_grade(self.case, ''))

    def test_junk_appended_fails(self):
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(self.expected) + ' extra'))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad['decision_count']
        self.assertTrue(self.run_grade(bad))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['subject_area'] = 'x'
        self.assertTrue(self.run_grade(bad))

    def test_wrong_category_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['column_metadata'][2]['data_category'] = 'text'
        self.assertTrue(self.run_grade(bad))

    def test_wrong_symbol_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['er_relationships'][0]['mermaid_symbol'] = '|o--o{'
        self.assertTrue(self.run_grade(bad))

    def test_wrong_handoff_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['process_flow'][2]['handoff'] = 'yes'
        self.assertTrue(self.run_grade(bad))

    def test_string_number_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['step_count'] = '5'
        self.assertTrue(self.run_grade(bad))

    def test_bool_for_int_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['column_count'] = True
        self.assertTrue(self.run_grade(bad))

    def test_one_char_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['process_flow'][0]['owner'] = 'Order Desc'
        self.assertTrue(self.run_grade(bad))

    def test_lowercased_name_fails(self):
        bad = copy.deepcopy(self.expected)
        bad['process_name'] = 'order fulfilment'
        self.assertTrue(self.run_grade(bad))

    def test_reordered_rows_fail(self):
        bad = copy.deepcopy(self.expected)
        bad['column_metadata'].reverse()
        self.assertTrue(self.run_grade(bad))


if __name__ == '__main__':
    unittest.main()
