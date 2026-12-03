from __future__ import annotations


def answer(facts):
    items = [{"item_type": it["item_type"], "size": it["size"]} for it in facts["items"]]
    return {"items": items}
