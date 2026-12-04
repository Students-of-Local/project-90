#!/usr/bin/env python3
'''Answer key for s0311: documentation pack from a data warehouse design note.'''
from __future__ import annotations

LOGICAL = {
    'integer': 'whole_number',
    'decimal': 'decimal_number',
    'text': 'text',
    'date': 'date_time',
    'timestamp': 'date_time',
    'boolean': 'flag',
}
CADENCE = {
    'nightly': 'daily',
    'weekly': 'weekly',
    'month_end': 'monthly',
    'on_request': 'ad_hoc',
}
SYMBOL = {
    'start': ('terminator', 1),
    'task': ('rectangle', 1),
    'decision': ('diamond', 2),
    'data_update': ('cylinder', 1),
    'end': ('terminator', 0),
}


def answer(facts):
    cols = facts['columns']
    tables = []
    for c in cols:
        if c['table'] not in tables:
            tables.append(c['table'])
    metadata = []
    for c in cols:
        metadata.append({
            'table': c['table'],
            'column': c['column'],
            'logical_type': LOGICAL[c['sql_type']],
            'key_role': c['key_role'],
            'allows_null': c['nullability'] == 'optional',
        })
    er = []
    for r in facts['relationships']:
        many = r['rows_per_parent'] == 'many_per_parent'
        parent_end = '||' if r['fk_nullability'] == 'required' else '|o'
        child_end = 'o{' if many else 'o|'
        er.append({
            'parent_table': r['parent_table'],
            'child_table': r['child_table'],
            'child_column': r['child_column'],
            'cardinality': 'one_to_many' if many else 'one_to_one',
            'notation': parent_end + '--' + child_end,
        })
    bp = []
    for p in facts['processes']:
        bp.append({
            'process_name': p['process_name'],
            'owner_team': p['owner_team'],
            'cadence': CADENCE[p['cadence']],
        })
    flow = []
    total = 0
    for s in facts['steps']:
        sym, arrows = SYMBOL[s['step_kind']]
        total += arrows
        flow.append({
            'step_name': s['step_name'],
            'lane': s['lane'],
            'symbol': sym,
            'arrows_out': arrows,
        })
    return {
        'table_count': len(tables),
        'metadata': metadata,
        'er_relationships': er,
        'business_processes': bp,
        'process_flow': flow,
        'arrow_total': total,
    }
