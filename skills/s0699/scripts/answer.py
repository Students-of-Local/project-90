from __future__ import annotations


def answer(facts):
    req = facts["required_items"]
    missing = []
    if req["iep_date"] == "absent":
        missing.append("iep_date")
    if req["parent_signature"] == "absent":
        missing.append("parent_signature")
    if req["evaluation_report"] == "absent":
        missing.append("evaluation_report")
    inconsistent = []
    logged = facts["service_minutes"]["logged_total"]
    required = facts["service_minutes"]["required_per_week"]
    if logged != required:
        inconsistent.append("service_minutes_mismatch")
    if missing and inconsistent:
        status = "incomplete_and_inconsistent"
    elif missing:
        status = "incomplete"
    elif inconsistent:
        status = "inconsistent"
    else:
        status = "complete_and_accurate"
    return {
        "student_id": facts["student"]["student_id"],
        "record_status": status,
        "missing_items": missing,
        "inconsistent_items": inconsistent,
        "total_service_minutes_logged": logged,
        "total_service_minutes_required": required,
    }
