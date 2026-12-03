from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(x) -> float:
    return float(Decimal(str(x)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    lines = []
    total = Decimal('0')
    for ln in facts['lines']:
        lt = (Decimal(str(ln['quantity'])) * Decimal(str(ln['unit_price']))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        total += lt
        lines.append({
            'part_name': ln['part_name'],
            'quantity': ln['quantity'],
            'status': ln['status'],
            'line_total': float(lt),
        })
    return {
        'shop': facts['shop'],
        'supplier': facts['supplier'],
        'order_date': facts['order_date'],
        'order_total': _money(total),
        'lines': lines,
    }
