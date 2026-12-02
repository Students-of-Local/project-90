from __future__ import annotations


def answer(facts):
    parts_out = []
    total = 0.0
    for p in facts["parts"]:
        on_hand = p["opening_stock"] + p["received"] - p["consumed"]
        need = on_hand <= p["reorder_threshold"]
        qty = p["reorder_qty"] if need else 0
        total += qty * p["unit_price"]
        parts_out.append({
            "part_name": p["part_name"],
            "on_hand": int(on_hand),
            "order_needed": bool(need),
            "order_quantity": int(qty),
        })
    return {"parts": parts_out, "total_order_cost": round(total, 2)}
