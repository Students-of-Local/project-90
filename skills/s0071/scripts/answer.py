from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _r2(x: Decimal) -> float:
    return float(x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    line_items = []
    base = Decimal('0')
    for it in facts['items']:
        q = Decimal(str(it['quantity']))
        u = Decimal(str(it['unit_cost']))
        sub = (q * u).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        base += sub
        line_items.append({
            'category': it['category'],
            'quantity': int(it['quantity']),
            'unit_cost': _r2(u),
            'subtotal': _r2(sub),
        })
    pct = Decimal(str(facts['contingency_percent']))
    cont = (base * pct / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    total = (base + cont).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return {
        'site': facts['site'],
        'line_items': line_items,
        'contingency': _r2(cont),
        'total': _r2(total),
    }
