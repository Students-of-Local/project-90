from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    project_name = facts["project_name"]
    pv = float(facts["planned_value"])
    ev = float(facts["earned_value"])
    ac = float(facts["actual_cost"])
    bac = float(facts["budget_at_completion"])

    cv = round(ev - ac, 2)
    sv = round(ev - pv, 2)
    cpi = round(ev / ac, 2)
    spi = round(ev / pv, 2)
    eac = round(bac / cpi, 2)

    if cv > 0:
        cost_status = "under_budget"
    elif cv == 0:
        cost_status = "on_budget"
    else:
        cost_status = "over_budget"

    if sv > 0:
        schedule_status = "ahead_of_schedule"
    elif sv == 0:
        schedule_status = "on_schedule"
    else:
        schedule_status = "behind_schedule"

    return {
        "project_name": project_name,
        "planned_value": pv,
        "earned_value": ev,
        "actual_cost": ac,
        "budget_at_completion": bac,
        "cost_variance": cv,
        "schedule_variance": sv,
        "cost_performance_index": cpi,
        "schedule_performance_index": spi,
        "estimate_at_completion": eac,
        "cost_status": cost_status,
        "schedule_status": schedule_status,
    }
