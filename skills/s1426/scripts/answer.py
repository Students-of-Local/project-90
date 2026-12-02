from __future__ import annotations


def answer(facts):
    items = []
    total = 0
    for it in facts["items"]:
        if it["on_hand"] <= it["reorder_point"]:
            status = "reorder"
            qty = it["order_qty"]
        else:
            status = "ok"
            qty = 0
        total += qty
        items.append({"part_name": it["part_name"], "status": status, "reorder_qty": qty})
    return {"plant_name": facts["plant_name"], "items": items, "total_reorder_qty": total}
