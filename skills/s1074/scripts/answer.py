#!/usr/bin/env python3
"""Reference answer for s1074: complete an inventory transfer form from a movement log."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

CENT = Decimal('0.01')


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    out_lines = []
    total = Decimal('0')
    units = 0
    posted = 0
    for ln in facts['lines']:
        qty = int(ln['qty'])
        on_hand = int(ln['on_hand'])
        reorder = int(ln['reorder_point'])
        cost = Decimal(str(ln['unit_cost']))
        if ln['movement'] != 'transfer':
            status = 'not_a_transfer'
            post = 0
        elif qty > on_hand:
            status = 'short_stock'
            post = max(on_hand, 0)
        else:
            post = qty
            status = 'reorder_needed' if on_hand - qty < reorder else 'ok'
        value = (cost * post).quantize(CENT, rounding=ROUND_HALF_UP)
        total += value
        units += post
        if post > 0:
            posted += 1
        out_lines.append({
            'item_code': ln['item_code'],
            'status': status,
            'qty_to_post': post,
            'line_value': float(value),
        })
    total = total.quantize(CENT, rounding=ROUND_HALF_UP)
    limit = Decimal(str(facts['approval_limit']))
    return {
        'form_no': facts['form_no'],
        'form_date': facts['form_date'],
        'from_location': facts['from_location'],
        'to_location': facts['to_location'],
        'debit_account': facts['to_account'],
        'credit_account': facts['from_account'],
        'lines': out_lines,
        'lines_posted': posted,
        'total_units': units,
        'total_value': float(total),
        'supervisor_signoff': 'required' if total > limit else 'not_required',
    }
