from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    policy_hours = facts["district_policy"]["min_concentrator_hours"]
    records_out = []
    non_compliant_count = 0
    concentrator_count = 0

    for item in facts["student_records"]:
        # 1. OSHA
        osha_compliant = "compliant" if item["osha_10_status"] == "passed" else "non_compliant"

        # 2. Attendance
        total_days = item["total_possible_days"]
        attended = item["days_attended"]
        att_pct = round((attended / total_days) * 100.0, 1) if total_days > 0 else 0.0

        if att_pct >= 90.0:
            att_status = "satisfactory"
        elif att_pct >= 85.0:
            att_status = "chronic_absenteeism_warning"
        else:
            att_status = "attendance_contract_required"

        # 3. Perkins V Concentrator
        is_concentrator = "yes" if item["perkins_course_hours_completed"] >= policy_hours else "no"
        if is_concentrator == "yes":
            concentrator_count += 1

        # 4. FERPA directory release
        ferpa_allowed = "no" if item["ferpa_opt_out"] == "yes" else "yes"

        # 5. Accommodations
        plan = item["iep_504_plan"]
        if plan == "none":
            accom_verified = "yes"
        else:
            accom_verified = "yes" if item["accommodations_documented"] == "yes" else "no"

        # 6. Competency completion
        tot_comp = item["total_required_competencies"]
        mastered = item["competencies_mastered"]
        comp_pct = round((mastered / tot_comp) * 100.0, 1) if tot_comp > 0 else 0.0

        # 7. Overall compliance
        is_compliant = (
            osha_compliant == "compliant"
            and att_status == "satisfactory"
            and accom_verified == "yes"
            and mastered == tot_comp
            and item["safety_agreement_on_file"] == "yes"
            and item["emergency_contact_verified"] == "yes"
        )
        overall_status = "complete_and_compliant" if is_compliant else "action_required"
        if overall_status == "action_required":
            non_compliant_count += 1

        records_out.append({
            "student_id": item["student_id"],
            "student_name": item["student_name"],
            "osha_10_compliant": osha_compliant,
            "attendance_rate_pct": att_pct,
            "attendance_status": att_status,
            "perkins_v_concentrator": is_concentrator,
            "ferpa_directory_release_allowed": ferpa_allowed,
            "iep_504_accommodations_verified": accom_verified,
            "competency_completion_rate_pct": comp_pct,
            "overall_record_status": overall_status,
        })

    return {
        "course_id": facts["course_id"],
        "term": facts["term"],
        "audit_date": facts["audit_date"],
        "total_enrolled": len(records_out),
        "records": records_out,
        "non_compliant_student_count": non_compliant_count,
        "program_perkins_concentrator_count": concentrator_count,
    }
