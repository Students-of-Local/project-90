from __future__ import annotations


def answer(facts):
    out = []
    for s in facts["students"]:
        missing = []
        if not s["date_of_birth"]:
            missing.append("date_of_birth")
        if not s["guardian_name"]:
            missing.append("guardian_name")
        if not s["enrollment_date"]:
            missing.append("enrollment_date")
        if not s["service_plan_date"]:
            missing.append("service_plan_date")
        if not s["consent_date"]:
            missing.append("consent_date")
        if s["attendance_entries"] == 0:
            missing.append("attendance_entry")
        conflict = s["date_conflict"]
        inconsistent = []
        if conflict == "enrollment_vs_service":
            inconsistent.append("enrollment_vs_service_date")
        elif conflict == "consent_vs_service":
            inconsistent.append("consent_vs_service_date")
        if inconsistent:
            status = "inconsistent"
            action = "correct_and_refile"
        elif missing:
            status = "incomplete"
            action = "request_missing_items"
        else:
            status = "complete"
            action = "file_as_is"
        if not inconsistent:
            inconsistent = ["none"]
        out.append({
            "student_id": s["student_id"],
            "record_status": status,
            "missing_fields": missing,
            "inconsistent_fields": inconsistent,
            "action": action,
        })
    return {"students": out}
