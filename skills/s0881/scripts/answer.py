"""Answer key for s0881: security shift log -> shift report."""
from __future__ import annotations

from datetime import date, timedelta

IRREGULAR = ("equipment_damage", "property_damage", "theft", "unauthorized_person", "unusual_occurrence")
HIGH_RISK = ("theft", "unauthorized_person")
NAMES = ["none", "minor", "major", "critical"]


def _severity(event, loss, action):
    if event not in IRREGULAR:
        return "none"
    if loss >= 5000 or (event in HIGH_RISK and action == "police_called"):
        return "critical"
    if loss >= 500 or action == "police_called" or event in HIGH_RISK:
        return "major"
    return "minor"


def answer(facts):
    rows = []
    total = 0.0
    count = 0
    top = 0
    for e in facts["entries"]:
        event = e["event"]
        loss = float(e["loss_value"])
        total += loss
        sev = _severity(event, loss, e["action_taken"])
        if event in IRREGULAR:
            section = "incident_report"
            count += 1
        else:
            section = "daily_activity"
        top = max(top, NAMES.index(sev))
        rows.append({
            "time": e["time"],
            "location": e["location"],
            "category": event,
            "section": section,
            "severity": sev,
        })
    shift = date.fromisoformat(facts["shift_date"])
    due = shift + timedelta(days=1) if count else shift
    if count == 0:
        status = "all_routine"
    elif top == 3:
        status = "escalate"
    else:
        status = "irregularities_logged"
    return {
        "site": facts["site"],
        "guard": facts["guard"],
        "shift_date": shift.isoformat(),
        "report_due": due.isoformat(),
        "entries": rows,
        "irregularity_count": count,
        "total_loss": round(total, 2),
        "highest_severity": NAMES[top],
        "overall_status": status,
    }
