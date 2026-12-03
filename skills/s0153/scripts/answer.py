from __future__ import annotations


def answer(facts):
    total = 0.0
    loads = 0
    for leg in facts["lanes"]:
        total += leg["rate_per_mile"] * leg["miles"] * leg["loads"]
        loads += leg["loads"]
    total += facts["overhead"]
    per_load = round(total / loads, 2) if loads else 0.0
    return {"lane": facts["lane"], "total_cost": round(total, 2), "cost_per_load": per_load}
