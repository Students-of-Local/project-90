import argparse
import hashlib
import json
import sys

SAMPLES = (352,)

CHANGE_TYPES = (
    'schema_migration',
    'index_rebuild',
    'query_optimization',
    'engine_upgrade',
)

CUES = {
    'schema_migration': ('schema migration', 'ddl update', 'table alteration'),
    'index_rebuild': ('index rebuild', 'reindexing', 'index recreation'),
    'query_optimization': (
        'query optimization',
        'stored procedure tuning',
        'plan rewrite',
    ),
    'engine_upgrade': ('engine upgrade', 'version upgrade', 'patch application'),
}

PREFIXES = ('CHG', 'DBCR', 'REQ', 'ALT', 'MIG', 'TKT', 'CR', 'WO', 'RFC', 'HDR')

SYSTEMS = (
    'LedgerDB',
    'HarborMart Inventory',
    'CivicPermit Archive',
    'Northline Billing',
    'Quarry Analytics',
    'Maple Street Catalog',
    'Ironwharf Orders',
    'Glasshouse CRM',
    'Redcedar Reporting',
    'Pebble Transit Tracker',
)

TEMPLATES = (
    'Operations note for {system}. Request {change_id} recorded work type {cue} and was exercised against a production-like workload. Before the change, p99 latency sat at {b} ms. Afterward the p99 reading was {p} ms, while the ceiling allowed is {m} ms. The window logged {e} errors and {d} mismatched rows.',
    chr(10).join((
        'Sign-off sheet',
        'Mismatched rows: {d}',
        'Errors seen: {e}',
        'Allowed p99 ceiling: {m} ms',
        'Measured p99 after: {p} ms',
        'Measured p99 before: {b} ms',
        'Work performed: {cue}',
        'System: {system}',
        'Ticket: {change_id}',
    )),
    'Team note about {change_id}. We finished {cue} on {system}. Query p99 moved from {b} ms to {p} ms. Policy caps that p99 at {m} ms. Error total came to {e}. Row diffs came to {d}.',
    'Lab book. Application under test is {system}. Identifier {change_id}. Category of work is {cue}. The 99th percentile beforehand was {b} milliseconds. The 99th percentile afterward was {p} milliseconds. The highest 99th percentile permitted was {m} milliseconds. Query or connection errors totaled {e}. Rows that differed totaled {d}.',
    '{change_id} against {system} left {d} differing rows and recorded {e} faults. The cap for p99 is {m} ms. Clocks showed {p} ms after {cue}, compared with {b} ms before that work.',
    chr(10).join((
        'Release candidate {change_id}',
        'Target system {system}',
        'Nature of change {cue}',
        'Prior p99 {b} ms',
        'Later p99 {p} ms',
        'Permitted p99 {m} ms',
        'Fault count {e}',
        'Mismatch count {d}',
    )),
    'Acceptance checklist. Item {change_id} is {cue} for host {system}. Pre-change p99 measured {b} ms. Post-change p99 measured {p} ms. Maximum allowable p99 is {m} ms. Observed error count {e}. Observed row discrepancy count {d}.',
    'Results blurb. Row discrepancies {d}. Error count {e}. Max allowed latency {m} ms. Post-change p99 latency {p} ms. Baseline p99 latency {b} ms. Classified as {cue}. Database {system}. Change id {change_id}.',
    'During acceptance on {system}, ticket {change_id} exercised {cue}. Earlier 99th percentile latency measured {b} ms and later 99th percentile latency measured {p} ms, against an allowable maximum of {m} ms. Testers counted {e} errors. The result sets disagreed in {d} rows.',
    '{system} // ticket {change_id} // {cue}. Before {b} ms p99. After {p} ms p99. Limit {m} ms p99. Errors {e}. Row discrepancies {d}.',
)


def digest_for(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def metrics(mode, a):
    if mode == 0:
        baseline = 180 + a[0] % 220
        post = 20 + a[1] % 100
        maximum = baseline + 40 + a[2] % 80
        errors = 0
        disc = 0
    elif mode == 1:
        maximum = 260 + a[3] % 300
        post = maximum
        baseline = 90 + a[4] % 100
        errors = 2 + a[5] % 5
        disc = 7 + a[6] % 8
    elif mode == 2:
        baseline = 100 + a[7] % 150
        maximum = baseline + 10 + a[8] % 40
        post = maximum + 15 + a[9] % 200
        errors = a[10] % 7
        disc = 1 + a[11] % 5
    elif mode == 3:
        baseline = 500 + a[12] % 400
        post = 100 + a[13] % 200
        maximum = baseline
        errors = 0
        disc = 3 + a[14] % 30
    elif mode == 4:
        baseline = 60 + a[15] % 20
        post = baseline + 1 + a[16] % 9
        maximum = post + 20 + a[17] % 30
        errors = 15 + a[18] % 50
        disc = 0
    elif mode == 5:
        baseline = 900 + a[19] % 500
        post = 200 + a[20] % 250
        maximum = 700 + a[21] % 150
        errors = 0
        disc = 40 + a[22] % 360
    elif mode == 6:
        baseline = 45 + a[23] % 30
        post = baseline
        maximum = baseline + 8 + a[24] % 15
        errors = a[25] % 4
        disc = 4 + a[26] % 6
    elif mode == 7:
        baseline = 30 + a[27] % 25
        post = 1500 + a[28] % 5000
        maximum = 70 + a[29] % 40
        errors = 8 + a[30] % 15
        disc = 23 + a[31] % 40
    elif mode == 8:
        baseline = 11 + a[1] % 7
        post = 0
        maximum = 21 + a[2] % 9
        errors = 4
        disc = 6
    else:
        baseline = 8000 + a[4] % 1200
        post = 8200 + a[5] % 1200
        if post == baseline:
            post = baseline + 17
        maximum = 7000 + a[6] % 400
        errors = 1
        disc = 2
    return baseline, post, maximum, errors, disc


def build_row(seed, sample_no, i):
    a = digest_for(seed, i)
    mode = i % 10
    baseline, post, maximum, errors, disc = metrics(mode, a)
    ctype = CHANGE_TYPES[i % len(CHANGE_TYPES)]
    cue = CUES[ctype][(i + a[16]) % len(CUES[ctype])]
    prefix = PREFIXES[i % len(PREFIXES)]
    serial = 1000 + int.from_bytes(a[12:14], 'big') % 9000
    change_id = f'{prefix}-{serial}'
    system = SYSTEMS[(i + a[15]) % len(SYSTEMS)]
    text = TEMPLATES[mode].format(
        system=system,
        change_id=change_id,
        cue=cue,
        b=baseline,
        p=post,
        m=maximum,
        e=errors,
        d=disc,
    )
    facts = {
        'change_id': change_id,
        'target_system': system,
        'change_type': ctype,
        'baseline_p99_latency_ms': baseline,
        'post_change_p99_latency_ms': post,
        'max_allowed_latency_ms': maximum,
        'error_count': errors,
        'row_discrepancy_count': disc,
    }
    return {
        'id': f'v-t{sample_no}-{i:02d}',
        'sample_no': sample_no,
        'input': text,
        'facts': facts,
    }


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    for sample_no in SAMPLES:
        for i in range(args.per_task):
            row = build_row(args.seed, sample_no, i)
            sys.stdout.write(json.dumps(row, ensure_ascii=True) + chr(10))


if __name__ == '__main__':
    main(sys.argv[1:])
