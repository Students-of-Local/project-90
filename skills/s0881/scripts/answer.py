"""Reference answer for s0881: shift log facts -> structured guard shift report."""
from __future__ import annotations

import datetime

ACTIVITY = {"patrol_round", "visitor_log", "system_check"}


def _minutes(hhmm: str) -> int:
    h, m = hhmm.strip().split(":")
    return int(h) * 60 + int(m)


def answer(facts):
    d0 = datetime.date.fromisoformat(facts["shift_date"])
    start = _minutes(facts["shift_start"])
    entries = []
    total = 0.0
    irregular = 0
    for e in facts["entries"]:
        t = _minutes(e["time"])
        day = d0 + datetime.timedelta(days=1) if t < start else d0
        hh, mm = divmod(t, 60)
        logged_at = "%s T%02d:%02d:00Z" % (day.isoformat(), hh, mm)
        logged_at = logged_at.replace(" ", "")
        cat = e["category"]
        loss = e["loss_usd"]
        action = e["action"]
        if cat in ACTIVITY:
            etype = "daily_activity"
            priority = "routine"
            follow = "none"
        else:
            etype = "irregularity"
            irregular += 1
            if cat in ("theft", "unauthorized_person") or loss >= 1000:
                priority = "urgent"
            else:
                priority = "review"
            if action == "police_called":
                follow = "police_report_copy"
            elif action == "facilities_called":
                follow = "work_order_copy"
            else:
                follow = "supervisor_review"
        total += loss
        entries.append({
            "logged_at": logged_at,
            "location": e["location"],
            "narrative": e["note"],
            "category": cat,
            "entry_type": etype,
            "priority": priority,
            "action_taken": action,
            "follow_up": follow,
            "loss_usd": loss,
        })
    return {
        "report_date": d0.isoformat(),
        "site": facts["site"],
        "officer": facts["officer"],
        "report_type": "activity_with_incidents" if irregular > 0 else "activity_only",
        "irregularity_count": irregular,
        "total_loss_usd": round(total, 2),
        "entries": entries,
    }
