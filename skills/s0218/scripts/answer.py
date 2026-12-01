from __future__ import annotations


def answer(facts):
    milestones = [{"name": m["name"], "status": m["status"]} for m in facts["milestones"]]
    on_time = sum(1 for m in milestones if m["status"] == "on_time")
    late = sum(1 for m in milestones if m["status"] == "late")
    return {
        "project": facts["project"],
        "milestones": milestones,
        "on_time_count": on_time,
        "late_count": late,
    }
