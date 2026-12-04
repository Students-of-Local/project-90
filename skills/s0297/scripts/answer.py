"""Answer key for s0297: decide the user notice for each web operations log entry."""
from __future__ import annotations

BASE = {
    "outage": ("problem", "banner_and_email", 0),
    "slowdown": ("problem", "banner", 0),
    "fixed": ("resolution", "banner", 0),
    "release": ("change", "banner", 3),
    "maintenance": ("change", "banner_and_email", 7),
}


def answer(facts):
    notices = []
    for e in facts["entries"]:
        notice_type, channel, lead = BASE[e["event_kind"]]
        if e["audience"] == "staff":
            channel = "email"
        elif e["event_kind"] == "fixed":
            channel = "banner_and_email" if int(e["impact_minutes"]) >= 60 else "banner"
        notices.append({
            "ticket_id": e["ticket_id"],
            "system": e["system"],
            "notice_type": notice_type,
            "audience": e["audience"],
            "channel": channel,
            "lead_days": lead,
        })
    return {"site": facts["site_name"], "notices": notices}
