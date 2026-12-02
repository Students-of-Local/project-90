"""Answer key for s0151: online store revenue, expenses and net profit.

Conventions:
- every amount is rounded half up to 2 decimals (dollars)
- gross_sales = units_sold * unit_price
- net_revenue = gross_sales - refunds
- platform_fees = fee_percent / 100 * net_revenue
- cost_of_goods = units_sold * cost_per_unit
- total_expenses = cost_of_goods + shipping_cost + advertising_cost + platform_fees
- net_profit = net_revenue - total_expenses
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _q(d):
    return d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def answer(facts):
    units = _d(facts['units_sold'])
    gross = _q(units * _d(facts['unit_price']))
    refunds = _q(_d(facts['refunds']))
    net = gross - refunds
    cogs = _q(units * _d(facts['cost_per_unit']))
    ship = _q(_d(facts['shipping_cost']))
    ad = _q(_d(facts['advertising_cost']))
    fees = _q(net * _d(facts['fee_percent']) / Decimal(100))
    total = cogs + ship + ad + fees
    profit = net - total
    return {
        'gross_sales': float(gross),
        'refunds': float(refunds),
        'net_revenue': float(net),
        'cost_of_goods': float(cogs),
        'shipping_cost': float(ship),
        'advertising_cost': float(ad),
        'platform_fees': float(fees),
        'total_expenses': float(total),
        'net_profit': float(profit),
    }
