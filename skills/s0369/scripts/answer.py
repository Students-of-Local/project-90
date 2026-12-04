from __future__ import annotations

from decimal import Decimal


def _rate(direction, measured, target):
    m = Decimal(str(measured))
    t = Decimal(str(target))
    if direction == 'higher_better':
        if m >= t:
            return 'effective'
        if m >= t * Decimal('0.9'):
            return 'needs_improvement'
        return 'ineffective'
    if m <= t:
        return 'effective'
    if m <= t * Decimal('1.1'):
        return 'needs_improvement'
    return 'ineffective'


def answer(facts):
    items = []
    for c in facts['controls']:
        items.append({
            'control_name': c['control_name'],
            'rating': _rate(c['direction'], c['measured'], c['target']),
        })
    eff = sum(1 for i in items if i['rating'] == 'effective')
    nim = sum(1 for i in items if i['rating'] == 'needs_improvement')
    ine = sum(1 for i in items if i['rating'] == 'ineffective')
    if ine > 0:
        overall = 'at_risk'
    elif nim > 0:
        overall = 'needs_work'
    else:
        overall = 'sound'
    return {
        'assessments': items,
        'effective_count': eff,
        'needs_improvement_count': nim,
        'ineffective_count': ine,
        'overall': overall,
    }
