from __future__ import annotations


def _verdict(rec):
    if rec['field_status'] == 'not_seen':
        return 'not_found'
    diffs = []
    if rec['db_serial'] != rec['field_serial']:
        diffs.append('serial')
    if rec['db_port'] != rec['field_port']:
        diffs.append('port')
    if rec['db_status'] != rec['field_status']:
        diffs.append('status')
    if not diffs:
        return 'verified'
    if len(diffs) == 1:
        return diffs[0] + '_mismatch'
    return 'multiple_mismatch'


def answer(facts):
    results = []
    for rec in facts['records']:
        results.append({'asset_tag': rec['asset_tag'], 'verdict': _verdict(rec)})
    count = sum(1 for r in results if r['verdict'] != 'verified')
    return {
        'site': facts['site'],
        'results': results,
        'mismatch_count': count,
        'overall': 'all_verified' if count == 0 else 'corrections_needed',
    }
