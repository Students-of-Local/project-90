from __future__ import annotations


def answer(facts):
    events = facts["events"]
    records = []
    total = 0.0
    for ev in events:
        cost = float(ev["parts_cost"])
        total += cost
        records.append({
            "date": ev["date"],
            "kind": ev["kind"],
            "description": ev["description"],
            "parts_cost": cost,
        })
    return {
        "asset_id": facts["device"]["asset_id"],
        "model": facts["device"]["model"],
        "records": records,
        "total_parts_cost": round(total, 2),
    }
