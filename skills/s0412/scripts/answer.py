from __future__ import annotations

import datetime as _dt


def _status(next_due: _dt.date, today: _dt.date) -> str:
    if next_due < today:
        return "overdue"
    if next_due == today:
        return "due"
    return "scheduled"


def answer(facts: dict) -> dict:
    today = _dt.date.fromisoformat(facts["units"][0]["today"])
    entries = []
    for u in facts["units"]:
        last = _dt.date.fromisoformat(u["last_service"])
        next_due = last + _dt.timedelta(days=int(u["interval_days"]))
        entries.append({
            "unit_id": u["unit_id"],
            "next_due": next_due.isoformat(),
            "status": _status(next_due, today),
        })
    return {
        "site": facts["site"],
        "report_date": today.isoformat(),
        "entries": entries,
    }
