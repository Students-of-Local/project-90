from __future__ import annotations


def answer(facts):
    total = round(sum(s["hours"] for s in facts["shifts"]), 2)
    overtime = round(max(0, total - facts["overtime_threshold"]), 2)
    items = []
    for it in facts["inventory"]:
        c = it["count"]
        if c == 0:
            status = "missing"
        elif c < it["minimum"]:
            status = "low"
        else:
            status = "ok"
        items.append({"item": it["item"], "on_hand": c, "status": status})
    return {"worker": facts["worker"], "total_hours": total, "overtime_hours": overtime, "items": items}
