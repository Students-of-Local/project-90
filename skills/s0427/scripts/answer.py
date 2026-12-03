from __future__ import annotations


def answer(facts):
    records = []
    for it in facts["items"]:
        records.append({
            "item_name": it["item_name"],
            "kind": it["kind"],
            "destination": it["destination"],
            "complete": "yes" if it["checksum_ok"] == "yes" else "no",
        })
    return {"robot_name": facts["robot_name"], "records": records}
