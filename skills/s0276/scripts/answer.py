from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal('0.01')
TOL = Decimal('0.005')


def _d(x):
    return Decimal(str(x))


def _q(x):
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def _eq(a, b):
    return abs(a - b) < TOL


def answer(facts):
    s = Decimal(-1) if facts['adjustment_kind'] == 'discount' else Decimal(1)
    old_pct = _d(facts['old_percent'])
    new_pct = _d(facts['new_percent'])
    old_thr = _d(facts['old_threshold'])
    new_thr = _d(facts['new_threshold'])
    fee = _d(facts['shipping_fee'])

    rows = []
    failed = 0
    at_or_above = 0
    below = 0
    for t in facts['tests']:
        sub = _d(t['subtotal'])
        obs = _d(t['observed_total'])
        base = _q(sub + fee)
        applied_new = _q(sub + s * sub * new_pct / 100 + fee)
        if sub >= new_thr:
            expected = applied_new
            at_or_above += 1
        else:
            expected = base
            below += 1
        if sub >= old_thr:
            old_total = _q(sub + s * sub * old_pct / 100 + fee)
        else:
            old_total = base
        if _eq(obs, expected):
            result = 'pass'
            cause = 'none'
        else:
            result = 'fail'
            failed += 1
            if _eq(obs, old_total):
                cause = 'old_rule_applied'
            elif sub >= new_thr and _eq(obs, base):
                cause = 'adjustment_missing'
            elif sub < new_thr and _eq(obs, applied_new):
                cause = 'adjustment_wrongly_applied'
            else:
                cause = 'other_mismatch'
        rows.append({
            'test_id': t['test_id'],
            'expected_total': float(expected),
            'result': result,
            'cause': cause,
        })

    if failed > 0:
        decision = 'hold'
    elif at_or_above == 0 or below == 0:
        decision = 'needs_more_tests'
    else:
        decision = 'approve'

    return {
        'change_id': facts['change_id'],
        'system_name': facts['system_name'],
        'results': rows,
        'tests_run': len(rows),
        'tests_failed': failed,
        'tests_at_or_above_threshold': at_or_above,
        'tests_below_threshold': below,
        'decision': decision,
    }
