from __future__ import annotations


def answer(facts):
    assignments = []
    total = 0
    for a in facts["assignments"]:
        assignments.append({
            "staff_member": a["staff_member"],
            "duty": a["duty"],
            "shift": a["shift"],
            "deadline": a["deadline"],
            "priority": a["priority"],
        })
        total += int(a["hours"])
    return {"assignments": assignments, "schedule_hours_total": total}
