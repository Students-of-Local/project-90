#!/usr/bin/env python3
"""Answer key for s0274: organize, check, adjust and weight a raw survey file."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

ORDER = ['east', 'north', 'south', 'west']


def answer(facts):
    lo = facts['valid_min']
    hi = facts['valid_max']
    miss = facts['missing_code']
    fill = facts['fill_value']
    pops = {}
    for p in facts['populations']:
        pops[p['region']] = p['population']
    recs = facts['records']

    seen = set()
    statuses = []
    adjusted = []
    for r in recs:
        rid = r['record_id']
        v = r['value']
        if rid in seen:
            status, adj = 'duplicate', 0
        elif v == miss:
            status, adj = 'missing', fill
        elif v < lo:
            status, adj = 'out_of_range', lo
        elif v > hi:
            status, adj = 'out_of_range', hi
        else:
            status, adj = 'ok', v
        seen.add(rid)
        statuses.append(status)
        adjusted.append(adj)

    counts = {}
    for r, st in zip(recs, statuses):
        if st != 'duplicate':
            counts[r['region']] = counts.get(r['region'], 0) + 1

    order = sorted(range(len(recs)), key=lambda i: (ORDER.index(recs[i]['region']), i))
    pos = {}
    for k, i in enumerate(order):
        pos[i] = k + 1

    out = []
    for i, r in enumerate(recs):
        if statuses[i] == 'duplicate':
            w = 0.0
        else:
            n = counts[r['region']]
            w = float((Decimal(pops.get(r['region'], 0)) / Decimal(n)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
        out.append({
            'record_id': r['record_id'],
            'sort_position': pos[i],
            'status': statuses[i],
            'adjusted_value': adjusted[i],
            'weight': w,
        })
    return {'records': out}
