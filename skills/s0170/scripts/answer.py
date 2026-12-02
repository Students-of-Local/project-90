from __future__ import annotations


def _status(target, actual):
    if actual == target:
        return "met"
    if actual > target:
        return "exceeded"
    return "missed"


def answer(facts):
    items = []
    for o in facts["objectives"]:
        items.append({
            "name": o["name"],
            "category": o["category"],
            "target": o["target"],
            "actual": o["actual"],
            "status": _status(o["target"], o["actual"]),
        })
    statuses = {i["status"] for i in items}
    if len(statuses) == 1:
        overall = statuses.pop()
    else:
        overall = "mixed"
    return {"period": facts["period"], "items": items, "overall": overall}
