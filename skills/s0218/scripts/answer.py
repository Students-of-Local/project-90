"""Answer key for s0218: monitor project milestones and deliverables."""
from __future__ import annotations

from datetime import date


def _d(text):
    return date.fromisoformat(str(text).strip())


def answer(facts):
    report = _d(facts["report_date"])
    out_items = []
    overdue = 0
    at_risk = 0
    for it in facts["items"]:
        due = _d(it["due_date"])
        fin = str(it["finished_date"]).strip()
        late = 0
        if fin.lower() != "none":
            fdate = _d(fin)
            if fdate <= due:
                status = "done_on_time"
            else:
                status = "done_late"
                late = (fdate - due).days
        elif due < report:
            status = "overdue"
            late = (report - due).days
        else:
            left = (due - report).days
            if left > 7:
                status = "upcoming"
            elif it["percent_complete"] < 50:
                status = "at_risk"
            else:
                status = "due_soon"
        if status == "overdue":
            overdue += 1
        if status == "at_risk":
            at_risk += 1
        out_items.append({
            "name": it["name"],
            "item_type": it["item_type"],
            "status": status,
            "days_late": late,
        })
    if overdue >= 2:
        overall = "red"
    elif overdue == 1 or at_risk >= 1:
        overall = "amber"
    else:
        overall = "green"
    return {
        "project": facts["project_name"],
        "items": out_items,
        "overdue_count": overdue,
        "at_risk_count": at_risk,
        "overall": overall,
    }
