"""Answer key for s0719: which logged repairs are major and need a supervisor notice."""
from __future__ import annotations


def answer(facts):
    threshold = facts["threshold"]
    items = []
    count = 0
    for row in facts["items"]:
        cost_big = row["estimate"] >= threshold
        hazard = row["condition"] == "safety_hazard"
        if cost_big and hazard:
            reason = "both"
        elif cost_big:
            reason = "cost_over_threshold"
        elif hazard:
            reason = "safety_hazard"
        else:
            reason = "none"
        notify = "no" if reason == "none" else "yes"
        if notify == "yes":
            count += 1
        items.append({"equipment": row["equipment"], "notify": notify, "reason": reason})
    return {"supervisor": facts["supervisor"], "items": items, "notify_count": count}
