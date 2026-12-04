"""Answer key for s0330: build the closed query plan from the facts."""
from __future__ import annotations

import re

FUNC = {
    'none': 'NONE',
    'count': 'COUNT',
    'average': 'AVG',
    'maximum': 'MAX',
    'minimum': 'MIN',
    'sum': 'SUM',
}
OP = {
    'equals': '=',
    'not_equals': '<>',
    'greater_than': '>',
    'less_than': '<',
    'at_least': '>=',
    'at_most': '<=',
    'contains': 'LIKE',
}
DIR = {'ascending': 'ASC', 'descending': 'DESC'}
NUM = re.compile(r'^-?\d+(\.\d+)?$')


def answer(facts):
    sel = facts['select_columns']
    has_agg = any(s['function'] != 'none' for s in sel)
    select = []
    for s in sel:
        select.append({
            'table': s['table'],
            'column': s['column'],
            'function': FUNC[s['function']],
            'group_by': bool(has_agg and s['function'] == 'none'),
        })
    joins = []
    for j in facts['joins']:
        joins.append({
            'left_table': j['left_table'],
            'left_column': j['left_column'],
            'right_table': j['right_table'],
            'right_column': j['right_column'],
        })
    filters = []
    for f in facts['filters']:
        op = OP[f['comparison']]
        is_num = op != 'LIKE' and NUM.match(f['value'].strip()) is not None
        filters.append({
            'table': f['table'],
            'column': f['column'],
            'operator': op,
            'value': f['value'],
            'value_type': 'number' if is_num else 'text',
        })
    order_by = []
    for o in facts['order_by']:
        order_by.append({
            'table': o['table'],
            'column': o['column'],
            'direction': DIR[o['direction']],
        })
    logic = 'OR' if facts['filter_logic'] == 'any_condition' and len(filters) >= 2 else 'AND'
    return {
        'script_language': facts['script_language'],
        'distinct': facts['duplicates'] == 'remove',
        'select': select,
        'from_table': facts['from_table'],
        'joins': joins,
        'filter_logic': logic,
        'filters': filters,
        'order_by': order_by,
        'row_limit': [int(n) for n in facts['row_limit']],
    }
