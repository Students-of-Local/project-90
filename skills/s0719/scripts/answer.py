from __future__ import annotations


def answer(facts: dict) -> dict:
    needs = facts["major_repair_needed"] == "yes"
    if not needs:
        urgency = "none"
    elif facts["severity"] == "high":
        urgency = "urgent"
    else:
        urgency = "routine"
    return {
        "notify": needs,
        "equipment": facts["equipment"],
        "urgency": urgency,
        "message": facts["message_basis"],
    }
