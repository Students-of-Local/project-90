from __future__ import annotations


def answer(facts: dict) -> dict:
    milestones = [
        {
            "name": m["name"],
            "status": m["status"],
            "delivered_count": int(m["delivered_count"]),
        }
        for m in facts["milestones"]
    ]
    return {"project": facts["project_name"], "milestones": milestones}
