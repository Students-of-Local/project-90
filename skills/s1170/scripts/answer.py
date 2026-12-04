from __future__ import annotations

from datetime import date


def _hours(start: str, end: str) -> float:
    sh, sm = (int(x) for x in start.split(":"))
    eh, em = (int(x) for x in end.split(":"))
    return round(((eh * 60 + em) - (sh * 60 + sm)) / 60.0, 2)


def answer(facts: dict) -> dict:
    staff = facts["staff"]
    tasks = facts["tasks"]
    schedule = [
        {"name": s["name"], "shift_hours": _hours(s["shift_start"], s["shift_end"])}
        for s in staff
    ]
    earliest = min(date.fromisoformat(t["due_date"]) for t in tasks) if tasks else None
    assignments = []
    for t in tasks:
        d = date.fromisoformat(t["due_date"])
        days = (d - earliest).days if earliest else 0
        assignments.append({
            "title": t["title"],
            "due_date": t["due_date"],
            "hours_needed": float(t["hours_needed"]),
            "priority": t["priority"],
            "days_until_due": int(days),
        })
    return {"schedule": schedule, "assignments": assignments}
