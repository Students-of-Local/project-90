from __future__ import annotations


def answer(facts: dict) -> dict:
    totals = {"repair": 0.0, "preventive_maintenance": 0.0}
    for item in facts["items"]:
        totals[item["category"]] += float(item["cost"])
    breakdown = [
        {"category": "repair", "cost": round(totals["repair"], 2)},
        {"category": "preventive_maintenance", "cost": round(totals["preventive_maintenance"], 2)},
    ]
    total = round(totals["repair"] + totals["preventive_maintenance"], 2)
    return {"site": facts["site"], "total_cost": total, "breakdown": breakdown}
