from __future__ import annotations


def _to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _to_hhmm(total: int) -> str:
    if total >= 24 * 60:
        return "23:59"
    return f"{total // 60:02d}:{total % 60:02d}"


def answer(facts: dict) -> dict:
    req = facts["request"]
    start = _to_min(req["start_time"])
    end_raw = start + int(req["duration_minutes"])
    end_s = _to_hhmm(end_raw)
    conflict = False
    for b in facts["calendar"]["bookings"]:
        bs = _to_min(b["start_time"])
        be = _to_min(b["end_time"])
        if start < be and bs < end_raw:
            conflict = True
            break
    return {
        "facility": facts["facility"]["name"],
        "party": req["party"],
        "date": req["date"],
        "start_time": req["start_time"],
        "end_time": end_s,
        "status": "conflict" if conflict else "booked",
    }
