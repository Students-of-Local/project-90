from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def answer(facts: dict) -> dict:
    parts_out = []
    for p in facts["parts"]:
        on_hand = p["on_hand_qty"]
        reorder = p["reorder_point"]
        below = on_hand < reorder
        order_qty = (p["order_up_to"] - on_hand) if below else 0
        value = Decimal(str(on_hand)) * Decimal(str(p["unit_cost"]))
        value = float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        parts_out.append({
            "part_number": p["part_number"],
            "description": p["description"],
            "status": "below_reorder" if below else "at_or_above_reorder",
            "order_quantity": int(order_qty),
            "on_hand_value": value,
        })
    return {"parts": parts_out}
