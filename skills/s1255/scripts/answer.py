from __future__ import annotations


RESULT = {
    "transcribe": "completed",
    "type": "completed",
    "proofread": "completed",
    "distribute": "completed",
    "file": "completed",
    "schedule": "pending",
}


def answer(facts: dict) -> dict:
    items = []
    for it in facts["items"]:
        items.append({
            "item_id": it["item_id"],
            "action": it["action"],
            "subject": it["subject"],
            "date": it["date"],
            "count": int(it["count"]),
            "result": RESULT[it["action"]],
        })
    return {"items": items}
