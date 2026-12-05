from __future__ import annotations


def answer(facts: dict) -> dict:
    student = facts["student"]
    enrollment = facts["enrollment"]
    consent = facts["consent"]
    iep = facts["iep"]
    services = facts["services"]
    attendance = facts["attendance"]
    notice = facts["notice"]

    checks = []
    actions = []

    # enrollment
    if enrollment["enrollment_present"] == "yes" and enrollment["enrollment_date"]:
        checks.append({"element": "enrollment_date", "status": "present"})
    else:
        checks.append({"element": "enrollment_date", "status": "missing"})

    # consent
    if consent["consent_status"] == "signed" and consent["consent_date"]:
        checks.append({"element": "consent_date", "status": "present"})
    else:
        checks.append({"element": "consent_date", "status": "missing"})
        actions.append({"action": "obtain_consent"})

    # IEP
    if iep["iep_status"] == "current" and iep["iep_date"]:
        checks.append({"element": "iep_date", "status": "present"})
    elif iep["iep_status"] == "overdue":
        checks.append({"element": "iep_date", "status": "inconsistent"})
        actions.append({"action": "complete_iep_review"})
    else:
        checks.append({"element": "iep_date", "status": "missing"})
        actions.append({"action": "complete_iep_review"})

    # service minutes
    if services["logged_minutes"] >= services["required_minutes"]:
        checks.append({"element": "service_minutes", "status": "present"})
    else:
        checks.append({"element": "service_minutes", "status": "inconsistent"})
        actions.append({"action": "record_service_minutes"})

    # attendance
    if 0 <= attendance["days_recorded"] <= attendance["days_in_session"] and attendance["days_in_session"] > 0:
        checks.append({"element": "attendance_days", "status": "present"})
    else:
        checks.append({"element": "attendance_days", "status": "inconsistent"})

    # guardian notice
    if notice["notice_sent"] == "yes" and notice["notice_date"]:
        checks.append({"element": "guardian_notice_date", "status": "present"})
    else:
        checks.append({"element": "guardian_notice_date", "status": "missing"})
        actions.append({"action": "send_guardian_notice"})

    corrections = [
        {"entry": c["entry"], "correct_value": c["correct_value"]}
        for c in facts["corrections"]
    ]
    if corrections:
        actions.append({"action": "correct_entry"})

    statuses = {c["status"] for c in checks}
    if "missing" in statuses:
        record_status = "incomplete"
    elif "inconsistent" in statuses:
        record_status = "inconsistent"
    else:
        record_status = "complete"

    if not actions:
        actions.append({"action": "none"})

    return {
        "student_id": student["student_id"],
        "record_status": record_status,
        "element_checks": checks,
        "entry_corrections": corrections,
        "follow_up_actions": actions,
    }
