from __future__ import annotations


def answer(facts: dict) -> dict:
    items = []
    for fb in facts["feedback_items"]:
        items.append({
            "item_id": fb["item_id"],
            "revision_needed": fb["revision_needed"],
            "status": fb["status"],
        })
    return {"project": facts["project"], "items": items}
