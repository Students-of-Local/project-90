"""Answer key for s0881: shift log facts -> structured security report."""
from __future__ import annotations

ROUTINE = ("patrol_completed", "visitor_logged", "delivery_received", "gate_check")
ALWAYS_POLICE = ("theft", "unauthorized_person")


def _entry(e):
    event = e["event"]
    if event in ROUTINE:
        section, itype, follow = "daily_activity", "none", "none"
    else:
        section, itype = "irregularity", event
        if event in ALWAYS_POLICE or e["police_notified"] == "yes":
            follow = "supervisor_and_police_report"
        else:
            follow = "supervisor_report"
    return {
        "time": e["time"],
        "location": e["location"],
        "section": section,
        "incident_type": itype,
        "follow_up": follow,
    }


def answer(facts):
    entries = [_entry(e) for e in facts["entries"]]
    count = sum(1 for e in entries if e["section"] == "irregularity")
    return {
        "site": facts["site"],
        "officer": facts["officer"],
        "shift_date": facts["shift_date"],
        "entries": entries,
        "irregularity_count": count,
        "report_type": "incident_report" if count >= 1 else "daily_log_only",
    }
