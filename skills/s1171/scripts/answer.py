from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(x: Decimal) -> float:
    return float(x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    bal = Decimal(str(facts['opening_balance']))
    for t in facts['transactions']:
        amt = Decimal(str(t['amount']))
        if t['kind'] == 'debit':
            bal += amt
        else:
            bal -= amt
    rate = Decimal(str(facts['commission_rate_percent'])) / Decimal('100')
    sales = Decimal(str(facts['sales_total']))
    commission = sales * rate
    return {
        'account_name': facts['account_name'],
        'closing_balance': _money(bal),
        'commission': _money(commission),
    }
