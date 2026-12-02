from __future__ import annotations

from decimal import Decimal


def _r(x):
    return float(Decimal(str(x)).quantize(Decimal('0.01')))


def answer(facts):
    methods = []
    for name in ['card', 'cash', 'check', 'bank_transfer']:
        t = sum(Decimal(str(p['amount'])) for p in facts['payments'] if p['method'] == name)
        if any(p['method'] == name for p in facts['payments']):
            methods.append({'method': name, 'total': _r(t)})
    cats = []
    for name in ['housekeeping', 'maintenance', 'utilities', 'supplies']:
        t = sum(Decimal(str(e['amount'])) for e in facts['expenditures'] if e['category'] == name)
        if any(e['category'] == name for e in facts['expenditures']):
            cats.append({'category': name, 'total': _r(t)})
    tc = sum(Decimal(str(p['amount'])) for p in facts['payments'])
    te = sum(Decimal(str(e['amount'])) for e in facts['expenditures'])
    return {
        'property_name': facts['property_name'],
        'period': facts['period'],
        'collected_by_method': methods,
        'expended_by_category': cats,
        'total_collected': _r(tc),
        'total_expended': _r(te),
        'net_balance': _r(tc - te),
    }
