from __future__ import annotations


def answer(facts):
    objectives = []
    for o in facts["objectives"]:
        status = "met" if o["actual"] >= o["target"] else "not_met"
        objectives.append({
            "name": o["name"],
            "target": o["target"],
            "actual": o["actual"],
            "status": status,
        })
    planned = facts["budget_planned"]
    actual = facts["budget_actual"]
    variance = round((actual - planned) / planned * 100, 2)
    return {
        "period": facts["period"],
        "objectives": objectives,
        "budget_planned": planned,
        "budget_actual": actual,
        "variance_percent": variance,
    }
