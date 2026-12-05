#!/usr/bin/env python3
'''Reference answer for family s0533: classify features of a results table.'''
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def answer(facts):
    mn = Decimal(str(facts['min_abs_log2fc']))
    pmax = Decimal(str(facts['max_adj_p']))
    out_features = []
    counts = {'up': 0, 'down': 0, 'not_significant': 0, 'excluded': 0}
    for f in facts['features']:
        diff = Decimal(str(f['log2_treated'])) - Decimal(str(f['log2_control']))
        p = Decimal(str(f['adj_p']))
        if f['call'] == 'absent':
            res = 'excluded'
        elif p > pmax:
            res = 'not_significant'
        elif diff >= mn:
            res = 'up'
        elif diff <= -mn:
            res = 'down'
        else:
            res = 'not_significant'
        counts[res] += 1
        rounded = float(diff.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
        if rounded == 0:
            rounded = 0.0
        out_features.append({'feature_id': f['feature_id'], 'log2fc': rounded, 'result': res})
    return {
        'dataset_id': facts['dataset_id'],
        'assay': facts['assay'],
        'features': out_features,
        'up_count': counts['up'],
        'down_count': counts['down'],
        'not_significant_count': counts['not_significant'],
        'excluded_count': counts['excluded'],
    }
