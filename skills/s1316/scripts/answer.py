from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(x) -> float:
    return float(Decimal(str(x)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    parts_out = []
    subtotal = Decimal('0')
    for p in facts['parts']:
        qty = int(p['quantity'])
        line = Decimal(str(p['unit_price'])) * qty
        subtotal += line
        parts_out.append({
            'part_number': p['part_number'],
            'part_name': p['part_name'],
            'quantity': qty,
            'line_total': _money(line),
        })
    labor = Decimal(str(facts['labor_hours'])) * Decimal(str(facts['labor_rate']))
    tax = subtotal * Decimal(str(facts['tax_rate'])) / Decimal('100')
    total = subtotal + labor + tax
    procedure = [{'step_no': int(s['step_no']), 'action': s['action']} for s in facts['procedure_steps']]
    return {
        'parts_needed': parts_out,
        'parts_subtotal': _money(subtotal),
        'labor_cost': _money(labor),
        'tax_amount': _money(tax),
        'total_cost': _money(total),
        'procedure': procedure,
    }
