"""Answer key for s0311: warehouse documentation from a design packet."""
from __future__ import annotations

CATEGORY = {
    'integer': 'numeric',
    'decimal': 'numeric',
    'varchar': 'text',
    'date': 'temporal',
    'timestamp': 'temporal',
}
KEY_TYPE = {'primary': 'primary', 'foreign': 'foreign', 'none': 'attribute'}
SHAPE = {'start': 'terminator', 'end': 'terminator', 'task': 'rectangle', 'decision': 'diamond'}


def answer(facts):
    columns = []
    for c in facts['columns']:
        columns.append({
            'table_name': c['table_name'],
            'column_name': c['column_name'],
            'data_category': CATEGORY[c['sql_type']],
            'key_type': KEY_TYPE[c['key_role']],
            'is_required': 'yes' if c['nullability'] == 'not_null' else 'no',
        })
    rels = []
    for r in facts['relationships']:
        card = 'one_to_one' if r['uniqueness'] == 'unique' else 'one_to_many'
        part = 'mandatory' if r['fk_nullability'] == 'not_null' else 'optional'
        left = '||' if part == 'mandatory' else '|o'
        right = 'o{' if card == 'one_to_many' else 'o|'
        rels.append({
            'child_table': r['child_table'],
            'parent_table': r['parent_table'],
            'fk_column': r['fk_column'],
            'cardinality': card,
            'parent_participation': part,
            'mermaid_symbol': left + '--' + right,
        })
    flow = []
    prev_owner = None
    for i, s in enumerate(facts['steps']):
        handoff = 'no' if prev_owner is None or s['owner'] == prev_owner else 'yes'
        flow.append({
            'step_no': i + 1,
            'step_name': s['step_name'],
            'owner': s['owner'],
            'shape': SHAPE[s['step_kind']],
            'next_step': s['next_step'],
            'handoff': handoff,
        })
        prev_owner = s['owner']
    return {
        'subject_area': facts['subject_area'],
        'process_name': facts['process_name'],
        'column_metadata': columns,
        'er_relationships': rels,
        'process_flow': flow,
        'column_count': len(columns),
        'relationship_count': len(rels),
        'step_count': len(flow),
        'decision_count': sum(1 for f in flow if f['shape'] == 'diamond'),
    }
