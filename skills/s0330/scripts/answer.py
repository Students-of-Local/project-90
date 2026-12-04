"""Answer key for s0330: plan a database query script from schema and ticket facts."""
from __future__ import annotations

from typing import Any

_CLI = {
    'sqlite': 'sqlite3',
    'postgresql': 'psql',
    'mysql': 'mysql',
    'oracle': 'sqlplus',
    'sqlserver': 'sqlcmd',
}
_PY = {
    'sqlite': 'sqlite3',
    'postgresql': 'psycopg2',
    'mysql': 'mysql-connector-python',
    'oracle': 'oracledb',
    'sqlserver': 'pyodbc',
}
_BIND = {
    'sqlite': 'qmark',
    'postgresql': 'percent_s',
    'mysql': 'percent_s',
    'oracle': 'colon_numbered',
    'sqlserver': 'qmark',
}
_LIMIT = {
    'sqlite': 'limit',
    'postgresql': 'limit',
    'mysql': 'limit',
    'oracle': 'fetch_first',
    'sqlserver': 'top',
}


def _driver(dialect: str, deliverable: str) -> str:
    if deliverable == 'sql_file':
        return 'none'
    if deliverable == 'shell_script':
        return _CLI[dialect]
    if deliverable == 'python_script':
        return _PY[dialect]
    return 'DBI'


def _bind(dialect: str, deliverable: str) -> str:
    if deliverable == 'python_script':
        return _BIND[dialect]
    if deliverable == 'r_script':
        return 'qmark'
    return 'none'


def _handling(deliverable: str, column_type: str) -> str:
    if deliverable in ('python_script', 'r_script'):
        return 'bind_parameter'
    if column_type in ('text', 'date'):
        return 'quoted_literal'
    return 'bare_literal'


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    dialect = facts['dialect']
    deliverable = facts['deliverable']
    items = facts['select_items']
    has_agg = any(i['aggregate'] != 'none' for i in items)
    has_plain = any(i['aggregate'] == 'none' for i in items)
    has_group = bool(has_agg and has_plain)
    limit = int(facts['row_limit'])
    select = [
        {
            'table': i['table'],
            'column': i['column'],
            'aggregate': i['aggregate'],
            'in_group_by': bool(has_group and i['aggregate'] == 'none'),
            'sort_direction': i['sort_direction'],
        }
        for i in items
    ]
    joins = [
        {
            'table': j['table'],
            'main_column': j['main_column'],
            'other_column': j['other_column'],
            'join_type': 'inner' if j['join_rule'] == 'matching_only' else 'left',
        }
        for j in facts['joins']
    ]
    filters = [
        {
            'table': f['table'],
            'column': f['column'],
            'operator': f['operator'],
            'value': f['value'],
            'value_handling': _handling(deliverable, f['column_type']),
        }
        for f in facts['filters']
    ]
    return {
        'driver': _driver(dialect, deliverable),
        'bind_style': _bind(dialect, deliverable),
        'limit_style': 'none' if limit == 0 else _LIMIT[dialect],
        'row_limit': limit,
        'has_group_by': has_group,
        'select': select,
        'joins': joins,
        'filters': filters,
    }
