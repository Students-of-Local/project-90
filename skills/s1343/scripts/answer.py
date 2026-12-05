from __future__ import annotations


def answer(facts):
    items = facts["items"]
    order = ["wristwatch", "pocket watch", "mantel clock", "wall clock", "alarm clock"]
    counts = []
    for t in order:
        q = sum(1 for it in items if it["timepiece_type"] == t)
        if q:
            counts.append({"timepiece_type": t, "quantity": q})
    out_items = [
        {
            "timepiece_type": it["timepiece_type"],
            "serial_number": it["serial_number"],
            "model_number": it["model_number"],
            "work_performed": it["work_performed"],
            "charge_dollars": float(it["charge_dollars"]),
        }
        for it in items
    ]
    total = round(sum(float(it["charge_dollars"]) for it in items), 2)
    return {
        "shop_name": facts["shop_name"],
        "counts": counts,
        "items": out_items,
        "total_charge_dollars": total,
    }
