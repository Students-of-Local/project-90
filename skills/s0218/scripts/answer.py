from __future__ import annotations

from datetime import date


def answer(facts: dict) -> dict:
    milestones = []
    for m in facts["milestones"]:
        planned = date.fromisoformat(m["planned_date"])
        actual = date.fromisoformat(m["actual_date"])
        variance = (actual - planned).days
        if variance > 0:
            status = "late"
        elif variance < 0:
            status = "early"
        else:
            status = "on_time"
        milestones.append({
            "milestone": m["name"],
            "status": status,
            "days_variance": variance,
            "deliverables_complete": m["deliverables_complete"],
            "deliverables_total": m["deliverables_total"],
        })
    return {"project": facts["project_name"], "milestones": milestones}
