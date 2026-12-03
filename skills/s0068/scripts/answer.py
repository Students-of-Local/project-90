"""Answer key for s0068: loss prevention exception and cash discrepancy review."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _c(x):
    return int((Decimal(str(x)) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def answer(facts):
    limits = facts['limits']
    tol = _c(facts['cash_tolerance'])
    esc = _c(facts['escalation_amount'])

    exception_reviews = []
    violations = 0
    for e in facts['exceptions']:
        over = _c(e['amount']) > _c(limits[e['exception_type']])
        if not over or e['approval'] == 'manager':
            d = 'adherent'
        elif e['approval'] == 'self':
            d = 'self_approved'
        else:
            d = 'missing_approval'
        if d != 'adherent':
            violations += 1
        exception_reviews.append({'txn_id': e['txn_id'], 'decision': d})

    cash_reviews = []
    net = 0
    flags = 0
    any_escalate = False
    for c in facts['cash']:
        v = _c(c['counted_cash']) - _c(c['expected_cash'])
        net += v
        size = abs(v)
        if size <= tol:
            d = 'within_tolerance'
        elif v > 0:
            d = 'overage_document'
        elif size >= esc:
            d = 'shortage_escalate'
            any_escalate = True
        else:
            d = 'shortage_document'
        if d != 'within_tolerance':
            flags += 1
        cash_reviews.append({'drawer_id': c['drawer_id'], 'variance': v / 100.0, 'decision': d})

    if any_escalate:
        overall = 'escalate'
    elif violations > 0 or flags > 0:
        overall = 'follow_up'
    else:
        overall = 'all_clear'

    return {
        'store_name': facts['store_name'],
        'exception_reviews': exception_reviews,
        'cash_reviews': cash_reviews,
        'net_variance': net / 100.0,
        'exception_violation_count': violations,
        'cash_flag_count': flags,
        'overall': overall,
    }
