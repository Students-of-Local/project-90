from __future__ import annotations


def answer(facts: dict) -> dict:
    sched = int(facts["actual_finish_day"]) - int(facts["planned_finish_day"])
    bv = float(facts["actual_cost"]) - float(facts["budget_total"])
    if bv > 0:
        status = "over_budget"
    elif bv < 0:
        status = "under_budget"
    else:
        status = "within_budget"
    return {
        "project": facts["project"],
        "schedule_variance_days": sched,
        "budget_variance": round(bv, 2),
        "cost_control_status": status,
    }
