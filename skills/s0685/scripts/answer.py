from __future__ import annotations


def answer(facts):
    missing = []
    inaccurate = []
    if facts["required_fields_present"] < 5:
        missing.append("guardian_contact")
    if facts["attendance_recorded_total"] != facts["attendance_computed_total"]:
        inaccurate.append("attendance_total")
    if facts["grade_entries_valid"] < 1:
        missing.append("grade_entry")
    if not missing:
        missing = ["none"]
    if not inaccurate:
        inaccurate = ["none"]
    has_missing = missing != ["none"]
    has_inacc = inaccurate != ["none"]
    if has_missing and has_inacc:
        status = "incomplete_and_inaccurate"
    elif has_missing:
        status = "incomplete"
    elif has_inacc:
        status = "inaccurate"
    else:
        status = "complete_and_accurate"
    corrections = sum(1 for x in missing + inaccurate if x != "none")
    return {
        "student_id": facts["student_id"],
        "record_status": status,
        "missing_fields": missing,
        "inaccurate_fields": inaccurate,
        "corrections": corrections,
    }
