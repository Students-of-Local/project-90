from __future__ import annotations

HOUR_LIMIT = 60


def answer(facts: dict) -> dict:
    total = facts["duty_hours"]
    return {
        "driver": facts["driver"],
        "vehicle": facts["vehicle"],
        "period": facts["period"],
        "total_hours": total,
        "hours_status": "exceeds" if total > HOUR_LIMIT else "within",
        "service_status": facts["service"]["status"],
        "last_service_date": facts["service"]["last_service_date"],
    }
