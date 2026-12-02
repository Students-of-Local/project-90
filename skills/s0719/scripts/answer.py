"""Answer key for s0719: supervisor notification for major AV equipment repairs."""
from __future__ import annotations

from decimal import Decimal


def answer(facts):
    threshold = Decimal(str(facts["major_repair_threshold"]))
    total = Decimal("0")
    count = 0
    out_items = []
    for it in facts["items"]:
        cost = Decimal(str(it["estimated_cost"]))
        if it["fault"] == "safety_hazard":
            major, priority = True, "immediate"
        elif cost >= threshold:
            major, priority = True, "standard"
        else:
            major, priority = False, "none"
        if major:
            count += 1
            total += cost
        out_items.append({
            "equipment": it["equipment"],
            "asset_tag": it["asset_tag"],
            "major_repair": major,
            "priority": priority,
        })
    return {
        "supervisor": facts["supervisor_name"],
        "notify_supervisor": count > 0,
        "major_count": count,
        "major_cost_total": float(total.quantize(Decimal("0.01"))),
        "items": out_items,
    }
