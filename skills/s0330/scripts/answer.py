#!/usr/bin/env python3
"""Reference answer for family s0330: query-script specification from a data request."""
from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    language = facts['language']
    engine = facts['engine']
    if language == 'sql_script':
        placeholder = 'inline_literal'
    elif engine == 'sqlite':
        placeholder = 'question_mark'
    else:
        placeholder = 'percent_s'

    types = {}
    for col in facts['schema_columns']:
        types[col['name']] = col['data_type']

    conditions = []
    for cond in facts['conditions']:
        col_type = types.get(cond['column'], 'text')
        if cond['operator'] != 'contains' and col_type in ('integer', 'real'):
            kind = 'number'
        else:
            kind = 'text'
        conditions.append({
            'column': cond['column'],
            'operator': cond['operator'],
            'value': cond['value'],
            'value_kind': kind,
        })

    page_size = int(facts['page_size'])
    start_page = int(facts['start_page'])
    page_count = int(facts['page_count'])

    return {
        'ticket_id': facts['ticket_id'],
        'table': facts['table_name'],
        'language': language,
        'placeholder': placeholder,
        'query_kind': facts['request_kind'],
        'select_columns': [{'name': c['name']} for c in facts['select_columns']],
        'conditions': conditions,
        'join_word': 'and' if facts['join_mode'] == 'all' else 'or',
        'sort_column': facts['sort_column'],
        'sort_direction': facts['sort_direction'],
        'row_limit': page_size * page_count,
        'row_offset': page_size * (start_page - 1),
        'output_format': facts['output_format'],
    }
