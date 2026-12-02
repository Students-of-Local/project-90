from __future__ import annotations

import math


def answer(facts: dict) -> dict:
    base = 0.0
    for item in facts["line_items"]:
        base += item["quantity"] * item["unit_cost"]
    base = round(base, 2)
    rate = facts["escalation_percent"] / 100.0
    periods = []
    total = 0.0
    for p in range(1, facts["periods"] + 1):
        cost = round(base * (1 + rate) ** p, 2)
        periods.append({"period": p, "cost": cost})
        total += cost
    return {
        "project": facts["project"],
        "base_total": base,
        "projected_total": round(total, 2),
        "period_costs": periods,
    }
