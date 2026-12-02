from __future__ import annotations


def answer(facts: dict) -> dict:
    events = []
    for ev in facts["service_events"]:
        events.append({"date": ev["date"], "kind": ev["kind"], "status": ev["status"]})
    return {
        "driver": facts["driver"],
        "vehicle": facts["vehicle"],
        "period_start": facts["period_start"],
        "period_end": facts["period_end"],
        "on_duty_hours": round(facts["total_on_duty_minutes"] / 60.0, 2),
        "driving_hours": round(facts["total_driving_minutes"] / 60.0, 2),
        "service_log": events,
    }
