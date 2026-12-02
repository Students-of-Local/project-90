from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "project_id": facts["project_id"],
        "site": facts["site"],
        "percent_complete": facts["percent_complete"],
        "milestones_completed": facts["milestones_completed"],
        "milestones_total": facts["milestones_total"],
        "status": facts["schedule_state"],
    }
