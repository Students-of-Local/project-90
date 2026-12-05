"""Reference answer for s0943: schedule one day of requests for one recreation facility."""
from __future__ import annotations


def answer(facts):
    open_h = facts["open_hour"]
    close_h = facts["close_hour"]
    max_h = facts["max_hours"]
    busy = []
    used = 0
    for b in facts["existing_bookings"]:
        busy.append((b["start_hour"], b["end_hour"]))
        used += b["end_hour"] - b["start_hour"]
    decisions = []
    for r in facts["requests"]:
        s = r["start_hour"]
        h = r["hours"]
        e = s + h
        if s < open_h or e > close_h:
            d = "rejected_outside_hours"
        elif h > max_h:
            d = "rejected_over_limit"
        elif any(s < be and bs < e for bs, be in busy):
            d = "rejected_conflict"
        else:
            d = "confirmed"
            busy.append((s, e))
            used += h
        decisions.append({"request_id": r["request_id"], "decision": d, "end_hour": e})
    free = max(0, (close_h - open_h) - used)
    return {
        "schedule_date": facts["schedule_date"],
        "facility_name": facts["facility_name"],
        "facility_type": facts["facility_type"],
        "decisions": decisions,
        "free_hours_left": free,
    }
