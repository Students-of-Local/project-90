from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(x: Decimal) -> float:
    return float(x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    parts_out = []
    for p in facts['parts']:
        eff = p['stock_on_hand'] + p['received_since_count']
        pipeline = eff + p['open_po_quantity']
        thr = p['reorder_threshold']
        if eff >= thr:
            decision = 'no_reorder'
            qty = 0
        elif pipeline >= thr:
            decision = 'reorder_covered_by_open_po'
            qty = 0
        else:
            decision = 'reorder'
            qty = thr - pipeline
        value = _money(Decimal(eff) * Decimal(str(p['unit_cost'])))
        parts_out.append({
            'part_number': p['part_number'],
            'description': p['description'],
            'effective_on_hand': eff,
            'reorder_decision': decision,
            'reorder_quantity': qty,
            'inventory_value': value,
        })
    return {'plant': facts['plant'], 'as_of': facts['as_of'], 'parts': parts_out}
