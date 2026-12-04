"""Answer key for s0330: query plan from ticket facts."""
from __future__ import annotations


def answer(facts):
    lang = {'sql': 'SQL', 'python': 'Python'}
    agg = {'none': 'none', 'count': 'COUNT', 'average': 'AVG', 'maximum': 'MAX', 'minimum': 'MIN'}
    cmp_ = {'equal': '=', 'greater': '>', 'at_least': '>=', 'less': '<', 'at_most': '<='}
    srt = {'ascending': 'ASC', 'descending': 'DESC', 'unsorted': 'NONE'}
    clause = {'return': 'select', 'filter': 'where', 'sort': 'order_by', 'unused': 'skip'}
    cols = []
    for c in facts['columns']:
        lit = 'not_applicable'
        if c['role'] == 'filter':
            lit = 'quoted' if c['data_type'] == 'text' else 'bare'
        cols.append({'name': c['name'], 'clause': clause[c['role']], 'literal': lit})
    return {
        'database': facts['database'],
        'table': facts['table'],
        'language': lang[facts['script_language']],
        'aggregate': agg[facts['aggregate']],
        'comparison': cmp_[facts['comparison']],
        'filter_value': facts['filter_value'],
        'sort_order': srt[facts['sort_direction']],
        'columns': cols,
    }
