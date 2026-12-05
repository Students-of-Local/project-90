"""Answer key for s0685: student records maintenance decisions."""
from __future__ import annotations

import datetime


def _norm(s):
    return " ".join(str(s).lower().split())


def _item_action(it):
    entry = str(it["file_entry"]).strip()
    st = it["source_type"]
    val = str(it["source_value"]).strip()
    if _norm(entry) == "[blank]":
        if st in ("official_document", "family_form") and _norm(val) != "[none]":
            return "add_entry"
        if it["requirement"] == "optional":
            return "leave_blank"
        return "request_missing"
    if st == "none" or _norm(val) == "[none]":
        return "no_change"
    if _norm(entry) == _norm(val):
        return "no_change"
    if st == "informal_note":
        return "verify_before_change"
    if str(it["source_date"]).strip() > str(it["file_entry_date"]).strip():
        return "update_entry"
    if st == "official_document":
        return "correct_error"
    return "verify_before_change"


def _decision(rq):
    who = rq["requester"]
    if who in ("parent_or_guardian", "school_official"):
        return "release"
    if who == "new_school":
        return "release_and_log"
    if who == "court_order":
        return "notify_parent_then_release"
    if rq["consent"] == "consent_on_file":
        return "release_and_log"
    return "deny"


def answer(facts):
    items = []
    for it in facts["items"]:
        items.append({"field": it["field"], "action": _item_action(it)})
    requests = []
    for rq in facts["requests"]:
        requests.append({"request_label": rq["request_label"], "decision": _decision(rq)})
    start = datetime.date.fromisoformat(str(facts["review_date"]).strip())
    due = start + datetime.timedelta(days=int(facts["follow_up_days"]))
    open_n = sum(1 for i in items if i["action"] in ("request_missing", "verify_before_change"))
    all_ok = all(i["action"] in ("no_change", "leave_blank") for i in items)
    return {
        "student_id": facts["student_id"],
        "items": items,
        "requests": requests,
        "follow_up_due": due.isoformat(),
        "open_follow_ups": open_n,
        "file_status": "no_action_needed" if all_ok else "action_needed",
    }
