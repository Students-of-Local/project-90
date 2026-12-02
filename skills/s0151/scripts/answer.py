"""Reference answer for s0151: online store revenue, fees, expenses, profit."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal('0.01')


def _d(x) -> Decimal:
    return Decimal(str(x))


def _money(x: Decimal) -> float:
    return float(x.quantize(CENT, rounding=ROUND_HALF_UP))


def answer(facts):
    gross = Decimal(0)
    refunds = Decimal(0)
    units = 0
    for o in facts['orders']:
        value = _d(o['quantity']) * _d(o['unit_price'])
        status = o['status']
        if status == 'shipped':
            gross += value
            units += int(o['quantity'])
        elif status == 'refunded':
            gross += value
            refunds += value
    gross = gross.quantize(CENT, rounding=ROUND_HALF_UP)
    refunds = refunds.quantize(CENT, rounding=ROUND_HALF_UP)
    net = gross - refunds
    fee = (net * _d(facts['marketplace_fee_percent']) / Decimal(100)).quantize(CENT, rounding=ROUND_HALF_UP)
    other = Decimal(0)
    for e in facts['expenses']:
        if e['category'] != 'owner_draw':
            other += _d(e['amount'])
    other = other.quantize(CENT, rounding=ROUND_HALF_UP)
    total = fee + other
    profit = net - total
    return {
        'gross_sales': _money(gross),
        'refunds': _money(refunds),
        'net_revenue': _money(net),
        'marketplace_fees': _money(fee),
        'other_expenses': _money(other),
        'total_expenses': _money(total),
        'net_profit': _money(profit),
        'units_sold': units,
    }
