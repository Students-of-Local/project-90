from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    course_id: str = facts["course_id"]
    program_type: str = facts["program_type"]
    required_hours: float = float(facts["required_hours"])
    skills_required: int = int(facts["skills_required"])
    students_facts: list[dict[str, Any]] = facts["students"]

    audited_roster: list[dict[str, Any]] = []
    fully_compliant_count: int = 0
    cert_eligible_count: int = 0

    for stu in students_facts:
        stu_id: str = stu["student_id"]
        stu_name: str = stu["student_name"]
        att_hrs: float = float(stu["attended_hours"])
        mu_hrs: float = float(stu["make_up_hours"])
        mu_appr: str = stu["make_up_approved"]
        skills_done: int = int(stu["skills_assessed"])
        score_pct: float = float(stu["competency_score_pct"])
        safety: str = stu["safety_agreement_on_file"]
        consent: str = stu["parent_consent_on_file"]

        rate_pct = round((att_hrs / required_hours) * 100.0, 1)
        earned_hrs = round(att_hrs + (mu_hrs if mu_appr == "yes" else 0.0), 1)

        if rate_pct >= 90.0:
            att_status = "satisfactory"
        elif rate_pct >= 85.0:
            att_status = "chronic_absenteeism"
        else:
            att_status = "truancy_warning"

        if skills_done >= skills_required and score_pct >= 80.0:
            comp_status = "mastered"
        elif score_pct >= 60.0:
            comp_status = "in_progress"
        else:
            comp_status = "not_proficient"

        is_compliant = (
            safety == "yes"
            and consent == "yes"
            and earned_hrs >= required_hours
            and comp_status == "mastered"
        )
        rec_compliance = "compliant" if is_compliant else "action_required"
        if is_compliant:
            fully_compliant_count += 1

        if comp_status == "mastered" and earned_hrs >= required_hours and safety == "yes":
            cert_eligible_count += 1

        audited_roster.append({
            "student_id": stu_id,
            "student_name": stu_name,
            "attendance_rate_pct": rate_pct,
            "hours_earned": earned_hrs,
            "attendance_status": att_status,
            "competency_status": comp_status,
            "record_compliance": rec_compliance,
        })

    total_enrolled = len(students_facts)

    if program_type == "health_science":
        retention = "archive_7_years"
    elif program_type == "industrial_trades":
        retention = "permanent_transcript_archive"
    else:
        retention = "archive_5_years"

    if fully_compliant_count == total_enrolled and total_enrolled > 0:
        audit_outcome = "certified"
    elif fully_compliant_count >= (total_enrolled / 2.0):
        audit_outcome = "conditional"
    else:
        audit_outcome = "non_compliant"

    return {
        "course_id": course_id,
        "audited_roster": audited_roster,
        "summary": {
            "total_enrolled": total_enrolled,
            "fully_compliant_count": fully_compliant_count,
            "industry_cert_eligible_count": cert_eligible_count,
            "retention_disposition": retention,
            "audit_outcome": audit_outcome,
        },
    }
