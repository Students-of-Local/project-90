from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "order_id": facts["order_id"],
        "items": [
            {"item_type": it["item_type"], "item_size": it["item_size"]}
            for it in facts["items"]
        ],
    }
