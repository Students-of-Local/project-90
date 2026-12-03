from __future__ import annotations


def answer(facts):
    out_milestones = []
    for m in facts["milestones"]:
        if m["actual_date"] == "none":
            status = "pending"
        elif m["actual_date"] <= m["planned_date"]:
            status = "on_time"
        else:
            status = "late"
        out_milestones.append({
            "milestone_name": m["milestone_name"],
            "status": status,
            "deliverable_name": m["deliverable_name"],
            "deliverable_complete": m["deliverable_status"] == "complete",
        })
    return {
        "project_name": facts["project_name"],
        "as_of_date": facts["as_of_date"],
        "milestones": out_milestones,
    }
