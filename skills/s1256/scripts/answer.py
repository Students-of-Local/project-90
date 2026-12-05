from __future__ import annotations

import datetime as _dt


def _d(s: str) -> _dt.date:
    return _dt.date.fromisoformat(s)


def answer(facts: dict) -> dict:
    as_of = _d(facts["as_of_date"])
    window = facts["follow_up_window_days"]
    items = []
    overdue_count = 0
    for it in facts["items"]:
        received = _d(it["received_date"])
        due = received + _dt.timedelta(days=window)
        outstanding = (as_of - received).days
        closed = it["closed"] == "yes"
        is_overdue = (not closed) and as_of > due
        if is_overdue:
            overdue_count += 1
        items.append({
            "ref": it["ref"],
            "owner": it["owner"],
            "follow_up_due": due.isoformat(),
            "days_outstanding": outstanding,
            "status": it["status"],
            "overdue": "yes" if is_overdue else "no",
        })
    return {
        "office": facts["office"],
        "as_of_date": as_of.isoformat(),
        "items": items,
        "overdue_count": overdue_count,
    }
