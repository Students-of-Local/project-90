"""Answer key for s0346: network documentation record."""
from __future__ import annotations

import calendar
from datetime import date

SECTION = {
    "router": "routing",
    "switch": "switching",
    "firewall": "security",
    "access_point": "wireless",
    "server": "servers",
}
ACTION = {
    "installed": "add_entry",
    "replaced": "update_entry",
    "reconfigured": "update_entry",
    "removed": "retire_entry",
    "verified": "no_change",
}
MONTHS = {"new_document": 3, "revision_update": 6, "no_update_needed": 6}


def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return date(y, m, day)


def answer(facts):
    entries = []
    added = updated = retired = 0
    for dev in facts["devices"]:
        act = ACTION[dev["change"]]
        if act == "add_entry":
            added += 1
        elif act == "update_entry":
            updated += 1
        elif act == "retire_entry":
            retired += 1
        entries.append({
            "hostname": dev["hostname"],
            "mgmt_ip": dev["mgmt_ip"],
            "section": SECTION[dev["device_type"]],
            "doc_action": act,
            "diagram_change": act in ("add_entry", "retire_entry"),
        })
    changed = added + updated + retired
    rev = int(facts["existing_doc_revision"])
    if changed == 0:
        mode = "no_update_needed"
        new_rev = rev
    elif rev == 0:
        mode = "new_document"
        new_rev = 1
    else:
        mode = "revision_update"
        new_rev = rev + 1
    done = date.fromisoformat(facts["completed_date"])
    due = add_months(done, MONTHS[mode])
    return {
        "site": facts["site"],
        "ticket_id": facts["ticket_id"],
        "doc_mode": mode,
        "new_revision": new_rev,
        "review_due_date": due.isoformat(),
        "added_count": added,
        "updated_count": updated,
        "retired_count": retired,
        "entries": entries,
    }
