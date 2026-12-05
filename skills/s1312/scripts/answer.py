from __future__ import annotations


def answer(facts):
    records = []
    for ev in facts["events"]:
        records.append({
            "date": ev["date"],
            "kind": ev["kind"],
            "description": ev["description"],
            "cost_usd": ev["cost_usd"],
        })
    return {
        "asset_tag": facts["equipment"]["asset_tag"],
        "model": facts["equipment"]["model"],
        "records": records,
    }
