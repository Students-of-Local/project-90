import argparse
import hashlib
import json

SAMPLE_NO = 330

DBS = ['Aster Genomics DB', 'Cobalt Variant Registry', 'Lumen Expression Archive', 'Mica Sample Bank', 'Orchid Read Archive', 'Pine Cohort DB', 'Quartz Assay Registry', 'Sable Variant DB', 'Tundra Expression DB', 'Umber Sample Registry']
TABLES = ['gene_expression', 'variant_calls', 'sample_metrics', 'read_depths', 'cohort_assays', 'expression_scores', 'variant_summary', 'assay_runs', 'sample_qc', 'gene_counts']
TEXT_COLS = ['gene_symbol', 'tissue', 'chrom', 'cohort', 'assay', 'sample_group', 'variant_class', 'batch']
INT_COLS = ['sample_id', 'read_depth', 'variant_id', 'batch_id', 'well_id', 'run_id', 'sample_count']
REAL_COLS = ['fold_change', 'p_value', 'score', 'coverage', 'expression', 'quality']
TEXT_FILTERS = ['liver', 'blood', 'screening cohort', 'tumor', 'normal', 'lung', 'kidney', 'control']

SCRIPT_CUES = {
    'sql': ['plain SQL script', 'a .sql file'],
    'python': ['Python script', 'python with sqlite3']
}
RETURN_CUES = ['report', 'show me', 'return']
FILTER_CUES = ['only rows where', 'restrict to rows where']
SORT_CUES = ['sort by', 'order by']
UNUSED_CUES = ['not needed', 'ignore']
UNSORTED_CUES = ['no sorting needed', 'any order']
COMPARISON_CUES = {
    'equal': ['is exactly', 'equals'],
    'greater': ['is above', 'is greater than'],
    'at_least': ['is at least', 'or more'],
    'less': ['is below', 'is less than'],
    'at_most': ['is at most', 'or less']
}
SORT_DIR_CUES = {
    'ascending': ['smallest first', 'ascending'],
    'descending': ['largest first', 'descending']
}

SPECS = [
    {'script': 'sql', 'agg': 'none', 'cmp': 'equal', 'sort': 'ascending', 'filter_kind': 'text', 'cols': [('text', 'return'), ('text', 'filter'), ('real', 'sort'), ('integer', 'return'), ('real', 'unused')]},
    {'script': 'python', 'agg': 'count', 'cmp': 'at_least', 'sort': 'unsorted', 'filter_kind': 'int', 'cols': [('integer', 'return'), ('integer', 'filter'), ('text', 'unused')]},
    {'script': 'sql', 'agg': 'average', 'cmp': 'greater', 'sort': 'descending', 'filter_kind': 'real', 'cols': [('real', 'return'), ('real', 'filter'), ('real', 'sort'), ('text', 'unused')]},
    {'script': 'python', 'agg': 'maximum', 'cmp': 'less', 'sort': 'ascending', 'filter_kind': 'neg', 'cols': [('integer', 'return'), ('integer', 'filter'), ('integer', 'sort'), ('text', 'unused')]},
    {'script': 'sql', 'agg': 'minimum', 'cmp': 'at_most', 'sort': 'descending', 'filter_kind': 'text', 'cols': [('text', 'return'), ('text', 'filter'), ('text', 'sort'), ('real', 'unused')]},
    {'script': 'python', 'agg': 'none', 'cmp': 'equal', 'sort': 'unsorted', 'filter_kind': 'text', 'cols': [('text', 'return'), ('text', 'filter'), ('integer', 'unused')]},
    {'script': 'sql', 'agg': 'count', 'cmp': 'greater', 'sort': 'ascending', 'filter_kind': 'real', 'cols': [('integer', 'return'), ('real', 'filter'), ('real', 'sort'), ('text', 'unused')]},
    {'script': 'python', 'agg': 'average', 'cmp': 'at_least', 'sort': 'descending', 'filter_kind': 'int', 'cols': [('real', 'return'), ('integer', 'filter'), ('real', 'sort'), ('text', 'unused')]},
    {'script': 'sql', 'agg': 'maximum', 'cmp': 'less', 'sort': 'unsorted', 'filter_kind': 'text', 'cols': [('text', 'return'), ('text', 'filter'), ('real', 'unused')]},
    {'script': 'python', 'agg': 'minimum', 'cmp': 'at_most', 'sort': 'ascending', 'filter_kind': 'real', 'cols': [('real', 'return'), ('real', 'filter'), ('real', 'sort'), ('integer', 'unused')]}
]

def digest(seed, n, key):
    return hashlib.sha256(f'{seed}-{n}-{key}'.encode()).hexdigest()

def pick(pool, seed, n, key):
    return pool[int(digest(seed, n, key), 16) % len(pool)]

def make_filter(spec, seed, n):
    kind = spec['filter_kind']
    if kind == 'text':
        return pick(TEXT_FILTERS, seed, n, 'filter')
    if kind == 'neg':
        return '-' + str(pick([1, 2, 3, 4, 5, 6, 7, 8, 9], seed, n, 'filter'))
    if kind == 'real':
        return pick(['0.05', '0.1', '0.25', '0.5', '0.75'], seed, n, 'filter')
    return str(pick([10, 20, 30, 40, 50, 60], seed, n, 'filter'))

def make_columns(spec, seed, n):
    used = set()
    cols = []
    for i, (dt, role) in enumerate(spec['cols']):
        if dt == 'text':
            pool = TEXT_COLS
        elif dt == 'integer':
            pool = INT_COLS
        else:
            pool = REAL_COLS
        name = pick(pool, seed, n, f'col{i}')
        tries = 0
        while name in used:
            tries += 1
            name = pick(pool, seed, n, f'col{i}-{tries}')
        used.add(name)
        cols.append({'name': name, 'data_type': dt, 'role': role})
    return cols

def build_row(spec, seed, n):
    db = pick(DBS, seed, n, 'db')
    table = pick(TABLES, seed, n, 'table')
    cols = make_columns(spec, seed, n)
    filter_value = make_filter(spec, seed, n)
    type_cue = {'text': 'TEXT', 'integer': 'INTEGER', 'real': 'REAL'}
    schema_str = ', '.join(c['name'] + ' ' + type_cue[c['data_type']] for c in cols)
    script_cue = pick(SCRIPT_CUES[spec['script']], seed, n, 'script')
    return_names = [c['name'] for c in cols if c['role'] == 'return']
    return_names_str = ', '.join(return_names)
    return_cue = pick(RETURN_CUES, seed, n, 'return')
    return_phrase = return_cue + ' ' + return_names_str
    agg = spec['agg']
    if agg == 'none':
        agg_clause = 'list each row'
    elif agg == 'count':
        agg_clause = 'how many rows'
    elif agg == 'average':
        agg_clause = 'average of ' + return_names_str
    elif agg == 'maximum':
        agg_clause = 'largest single value of ' + return_names_str
    else:
        agg_clause = 'smallest single value of ' + return_names_str
    request = return_phrase + '; ' + agg_clause
    filter_col = next(c for c in cols if c['role'] == 'filter')
    cmp_cue = pick(COMPARISON_CUES[spec['cmp']], seed, n, 'cmp')
    filter_cue = pick(FILTER_CUES, seed, n, 'filtercue')
    filter_phrase = filter_cue + ' ' + filter_col['name'] + ' ' + cmp_cue + ' ' + filter_value
    sort_col = next((c for c in cols if c['role'] == 'sort'), None)
    if sort_col:
        sort_cue = pick(SORT_CUES, seed, n, 'sortcue')
        dir_cue = pick(SORT_DIR_CUES[spec['sort']], seed, n, 'dir')
        sort_phrase = sort_cue + ' ' + sort_col['name'] + ' ' + dir_cue
    else:
        sort_phrase = pick(UNSORTED_CUES, seed, n, 'dir')
    unused = [c for c in cols if c['role'] == 'unused']
    unused_phrase = '; '.join(c['name'] + ' ' + pick(UNUSED_CUES, seed, n, 'unused' + c['name']) for c in unused)
    details = '; '.join(p for p in [filter_phrase, sort_phrase, unused_phrase] if p)
    ref = digest(seed, n, 'ref')[:6].upper()
    template = n % 10
    if template == 0:
        text = f'''Support ticket {ref} - {db}

Database: {db}
Table: {table}
Schema in order: {schema_str}.

Requester asks for {script_cue}. {request}. {details}.'''
    elif template == 1:
        text = f'''Work order {ref}

System of record: {db}. Target table: {table}.

Columns, in schema order: {schema_str}.

Deliverable: {script_cue}. {request}. {details}.'''
    elif template == 2:
        text = f'''Data dictionary excerpt for {db}, table {table}.

Field order: {schema_str}.

Change request {ref}: produce {script_cue}. {request}. {details}.'''
    elif template == 3:
        text = f'''Lab request {ref}

From the {db} schema, table {table}, columns in order: {schema_str}.

Please prepare {script_cue}. {request}. {details}.'''
    elif template == 4:
        text = f'''Runbook note {ref}

Source: {db}. Table: {table}. Schema order: {schema_str}.

Task: write {script_cue}. {request}. {details}.'''
    elif template == 5:
        text = f'''Email thread {ref}

We need a query against {db}, table {table}. The columns are {schema_str}, in that order.

Ask: {script_cue}. {request}. {details}.'''
    elif template == 6:
        text = f'''Spreadsheet tab {ref}

Database {db}; table {table}. Column list in schema order: {schema_str}.

Instruction: {script_cue}. {request}. {details}.'''
    elif template == 7:
        text = f'''Ticket {ref} (analytics queue)

Target: {db} / {table}. Schema: {schema_str}.

Please write {script_cue}. {request}. {details}.'''
    elif template == 8:
        text = f'''Memo {ref}

For {db}, table {table}, the schema order is {schema_str}.

Requested artifact: {script_cue}. {request}. {details}.'''
    else:
        text = f'''Change note {ref}

Database: {db}. Table: {table}. Fields in order: {schema_str}.

Build {script_cue}. {request}. {details}.'''
    facts = {
        'database': db,
        'table': table,
        'script_language': spec['script'],
        'aggregate': spec['agg'],
        'comparison': spec['cmp'],
        'filter_value': filter_value,
        'sort_direction': spec['sort'],
        'columns': cols
    }
    row_id = 'v-' + digest(seed, n, 'id')[:12]
    return {'id': row_id, 'sample_no': SAMPLE_NO, 'input': text, 'facts': facts}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    for n in range(args.per_task):
        spec = SPECS[n % len(SPECS)]
        row = build_row(spec, args.seed, n)
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
