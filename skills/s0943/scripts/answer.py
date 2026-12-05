"""Reference answer for s0943: schedule requests onto recreation facility units."""
from __future__ import annotations

MAX_HOURS = {
    "tennis_court": 2,
    "bowling_lane": 2,
    "softball_diamond": 3,
    "golf_course": 5,
}


def answer(facts):
    kind = facts["facility_kind"]
    max_h = MAX_HOURS[kind]
    open_h = int(facts["open_hour"])
    close_h = int(facts["close_hour"])
    units = int(facts["unit_count"])
    busy = set()
    for b in facts["existing_bookings"]:
        for h in range(int(b["start_hour"]), int(b["end_hour"])):
            busy.add((int(b["unit"]), h))
    schedule = []
    booked = 0
    for r in facts["requests"]:
        s = int(r["start_hour"])
        n = int(r["hours"])
        decision = "full"
        unit = 0
        start = 0
        if n > max_h:
            decision = "too_long"
        elif s < open_h or s + n > close_h:
            decision = "outside_hours"
        else:
            for u in range(1, units + 1):
                if all((u, h) not in busy for h in range(s, s + n)):
                    decision = "booked"
                    unit = u
                    start = s
                    for h in range(s, s + n):
                        busy.add((u, h))
                    booked += 1
                    break
        schedule.append(
            {"group": r["group"], "decision": decision, "unit": unit, "start_hour": start}
        )
    return {"schedule": schedule, "booked_count": booked}
