from __future__ import annotations


def answer(facts):
    items = []
    total = 0
    for it in facts["items"]:
        flag = it["awaiting_visual_check"]
        if flag == "yes":
            total += 1
        items.append({
            "item_name": it["item_name"],
            "open_modifications": it["open_modifications"],
            "awaiting_visual_check": flag,
        })
    return {
        "project_name": facts["project_name"],
        "items": items,
        "total_awaiting_visual_check": total,
    }
