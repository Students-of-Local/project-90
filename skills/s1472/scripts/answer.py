from __future__ import annotations

from datetime import date as _date


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


SUMMARY = {
    "accident": "Accident report prepared.",
    "unscheduled_stop": "Unscheduled stop report prepared.",
    "delay": "Delay report prepared.",
}


def answer(facts: dict) -> dict:
    inc = facts["incident"]
    kind = inc["kind"]
    delay = _minutes(inc["actual_departure"]) - _minutes(inc["scheduled_departure"])
    if delay < 0:
        delay = 0
    return {
        "kind": kind,
        "yard": inc["yard"],
        "train_symbol": inc["train_symbol"],
        "date": _date.fromisoformat(inc["date"]).isoformat(),
        "duration_minutes": int(inc["duration_minutes"]),
        "delay_minutes": delay,
        "report_summary": SUMMARY[kind],
    }
