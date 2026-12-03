from __future__ import annotations


def answer(facts):
    status = facts["status"]
    return {
        "unit_name": facts["unit_name"],
        "interval_days": int(facts["interval_days"]),
        "next_due_day": int(facts["due_day"]),
        "status": status,
    }
