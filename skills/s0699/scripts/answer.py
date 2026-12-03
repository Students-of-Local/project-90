"""Compute the expected record-check answer from the facts."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    iep = facts["iep"]
    services = facts["services"]
    record = facts["record_fields"]
    if iep["iep_status"] == "missing":
        iep_status = "missing"
    elif iep["days_since_iep_review"] > iep["review_interval_days"]:
        iep_status = "overdue"
    else:
        iep_status = "current"
    service_log_status = (
        "complete"
        if services["sessions_logged"] == services["sessions_required"]
        else "incomplete"
    )
    return {
        "student_id": facts["student"]["student_id"],
        "iep_status": iep_status,
        "consent_status": facts["consent"]["consent_status"],
        "service_log_status": service_log_status,
        "record_complete": record["fields_present"] == record["fields_required"],
    }
