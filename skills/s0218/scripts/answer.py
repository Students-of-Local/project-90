"""Reference answer for s0218: monitor project milestones and deliverables."""
from __future__ import annotations

from datetime import date

RISK_PCT = 50


def _d(text):
    return date.fromisoformat(str(text).strip())


def _status(item, report, look):
    due = _d(item["due_date"])
    fin = _d(item["finish_date"])
    if item["state"] == "complete":
        return "done_on_time" if fin <= due else "done_late"
    if due < report:
        return "overdue"
    if fin > due:
        return "slipping"
    if due <= look and item["percent_complete"] < RISK_PCT:
        return "at_risk"
    return "on_track"


def answer(facts):
    report = _d(facts["report_date"])
    look = _d(facts["lookahead_end"])
    rows = []
    for it in facts["items"]:
        rows.append({"id": it["item_id"], "status": _status(it, report, look)})
    statuses = [r["status"] for r in rows]
    overdue = statuses.count("overdue")
    slipping = statuses.count("slipping")
    at_risk = statuses.count("at_risk")
    if overdue > 0:
        overall = "red"
    elif slipping + at_risk > 0:
        overall = "amber"
    else:
        overall = "green"
    return {
        "project": facts["project"],
        "items": rows,
        "overdue_count": overdue,
        "slipping_count": slipping,
        "at_risk_count": at_risk,
        "overall": overall,
    }
