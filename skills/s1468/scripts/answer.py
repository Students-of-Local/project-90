from __future__ import annotations


def answer(facts: dict) -> dict:
    entries = []
    total = 0.0
    for e in facts["entries"]:
        h = float(e["hours"])
        total += h
        entries.append({"date": e["date"], "label": e["label"], "hours": h, "status": e["status"]})
    return {
        "driver": facts["driver"],
        "vehicle": facts["vehicle"],
        "log_kind": facts["log_kind"],
        "entries": entries,
        "total_hours": round(total, 2),
    }
