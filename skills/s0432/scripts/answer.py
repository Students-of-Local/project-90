from __future__ import annotations


def answer(facts):
    checklist = [
        {"area": e["area"], "item": e["item"], "status": e["status"]}
        for e in facts["checklist"]
    ]
    return {"project_name": facts["project_name"], "checklist": checklist}
