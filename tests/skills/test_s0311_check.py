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


check = _load('check')
ans = _load('answer')

INPUT = '''Order mart design note, Harbor Supply Co

Column listing
customer.customer_id | BIGINT | PRIMARY KEY | NOT NULL
customer.signup_date | DATE | non-key | NULLABLE
order_header.order_id | BIGINT | PRIMARY KEY | NOT NULL
order_header.customer_id | BIGINT | FOREIGN KEY | NOT NULL
order_header.total_amt | NUMERIC(12,2) | non-key | NULLABLE

Foreign keys
order_header.customer_id -> customer.customer_id | many rows per parent | NOT NULL

Business processes
Order Fulfilment | owner Logistics Team | runs nightly

Process steps (step | kind | lane)
1. Order received | start event | Sales Desk
2. Credit ok? | yes/no gate | Billing Clerk
3. Post invoice | writes to table | Billing Clerk
4. Order closed | end event | Sales Desk
'''

FACTS = {
    'columns': [
        {'table': 'customer', 'column': 'customer_id', 'sql_type': 'integer', 'key_role': 'primary_key', 'nullability': 'required'},
        {'table': 'customer', 'column': 'signup_date', 'sql_type': 'date', 'key_role': 'plain', 'nullability': 'optional'},
        {'table': 'order_header', 'column': 'order_id', 'sql_type': 'integer', 'key_role': 'primary_key', 'nullability': 'required'},
        {'table': 'order_header', 'column': 'customer_id', 'sql_type': 'integer', 'key_role': 'foreign_key', 'nullability': 'required'},
        {'table': 'order_header', 'column': 'total_amt', 'sql_type': 'decimal', 'key_role': 'plain', 'nullability': 'optional'},
    ],
    'relationships': [
        {'child_table': 'order_header', 'child_column': 'customer_id', 'parent_table': 'customer',
         'rows_per_parent': 'many_per_parent', 'fk_nullability': 'required'},
    ],
    'processes': [
        {'process_name': 'Order Fulfilment', 'owner_team': 'Logistics Team', 'cadence': 'nightly'},
    ],
    'steps': [
        {'step_name': 'Order received', 'lane': 'Sales Desk', 'step_kind': 'start'},
        {'step_name': 'Credit ok?', 'lane': 'Billing Clerk', 'step_kind': 'decision'},
        {'step_name': 'Post invoice', 'lane': 'Billing Clerk', 'step_kind': 'data_update'},
        {'step_name': 'Order closed', 'lane': 'Sales Desk', 'step_kind': 'end'},
    ],
}

EXPECTED = ans.answer(FACTS)
CASE = {'input': INPUT, 'expected': EXPECTED}


class S0311Check(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual(EXPECTED['table_count'], 2)
        self.assertEqual(EXPECTED['arrow_total'], 4)
        self.assertEqual(EXPECTED['er_relationships'][0]['notation'], '||--o{')
        self.assertEqual(EXPECTED['metadata'][1]['logical_type'], 'date_time')
        self.assertEqual(EXPECTED['business_processes'][0]['cadence'], 'daily')

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_passes(self):
        out = '```json' + chr(10) + json.dumps(EXPECTED) + chr(10) + '```'
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ''))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + ' thanks'))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad['arrow_total']
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_text_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['metadata'][0]['table'] = 'x'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['table_count'] = '2'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad['metadata'][0]['allows_null'] = 'false'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['business_processes'][0]['owner_team'] = 'Logistics Teams'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad['arrow_total'] = 5
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_timestamp_style_mistake_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['metadata'][1]['logical_type'] = 'text'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_notation_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['er_relationships'][0]['notation'] = '|o--o{'
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_runtime_catches_inconsistent_arrows(self):
        bad = copy.deepcopy(EXPECTED)
        bad['process_flow'][1]['arrows_out'] = 1
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_dropped_row_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad['process_flow'].pop()
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == '__main__':
    unittest.main()
