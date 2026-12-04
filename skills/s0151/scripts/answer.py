from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CATEGORIES = ['inventory', 'shipping', 'advertising', 'software',
              'platform_fees', 'payment_processing', 'other']


def _d(x):
    return Decimal(str(x))


def _r(x):
    return x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def answer(facts):
    orders = []
    gross = Decimal('0.00')
    refunds = Decimal('0.00')
    for o in facts['orders']:
        line = _r(_d(o['quantity']) * _d(o['unit_price'])
                  * (Decimal(100) - _d(o['discount_percent'])) / Decimal(100))
        status = o['status']
        if status in ('shipped', 'refunded'):
            gross += line
        if status == 'refunded':
            refunds += line
        orders.append({'order_id': o['order_id'], 'status': status,
                       'line_total': float(line)})
    net = gross - refunds
    fee = _r(gross * _d(facts['processing_fee_percent']) / Decimal(100))
    totals = {c: Decimal('0.00') for c in CATEGORIES}
    totals['payment_processing'] = fee
    for e in facts['expenses']:
        totals[e['category']] += _r(_d(e['amount']))
    total_exp = sum(totals.values(), Decimal('0.00'))
    profit = net - total_exp
    return {
        'orders': orders,
        'gross_sales': float(gross),
        'refunds': float(refunds),
        'net_revenue': float(net),
        'expenses_by_category': [{'category': c, 'total': float(totals[c])} for c in CATEGORIES],
        'total_expenses': float(total_exp),
        'net_profit': float(profit),
    }
