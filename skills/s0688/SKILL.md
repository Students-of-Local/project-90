---
name: s0688
description: Audit, reconcile, and maintain CTE student records for compliance with OSHA, FERPA, Perkins V, and district policy.
---

# CTE Student Records Maintenance and Compliance Audit

Maintain accurate and complete secondary Career and Technical Education (CTE) student records across OSHA safety certification, Perkins V contact hours, FERPA media/directory privacy, IEP/504 accommodations, competencies, and attendance compliance.

## Output Format
Return ONLY a raw JSON object (no markdown formatting, no ``` json fences, no prose):
{
  "course_id": "<from input course_id>",
  "term": "<from input term>",
  "audit_date": "<from input audit_date>",
  "total_enrolled": <integer count of students in audit>,
  "records": [
    {
      "student_id": "<student_id>",
      "student_name": "<student_name>",
      "osha_10_compliant": "compliant" | "non_compliant",
      "attendance_rate_pct": <rounded to 1 decimal place>,
      "attendance_status": "satisfactory" | "chronic_absenteeism_warning" | "attendance_contract_required",
      "perkins_v_concentrator": "yes" | "no",
      "ferpa_directory_release_allowed": "yes" | "no",
      "iep_504_accommodations_verified": "yes" | "no",
      "competency_completion_rate_pct": <rounded to 1 decimal place>,
      "overall_record_status": "complete_and_compliant" | "action_required"
    }
  ],
  "non_compliant_student_count": <integer count with overall_record_status == 'action_required'>,
  "program_perkins_concentrator_count": <integer count with perkins_v_concentrator == 'yes'>
}

## Rules & Evaluation Steps
1. Copy `course_id`, `term`, `audit_date`, `student_id`, and `student_name` character-for-character from the input.
2. `total_enrolled` is the number of student entries in `student_records`.
3. For each student:
   a. `osha_10_compliant`: "compliant" if `osha_10_status` is "passed"; otherwise "non_compliant".
   b. `attendance_rate_pct`: `round((days_attended / total_possible_days) * 100, 1)`.
   c. `attendance_status`:
      - "satisfactory" if `attendance_rate_pct` >= 90.0
      - "chronic_absenteeism_warning" if 85.0 <= `attendance_rate_pct` < 90.0
      - "attendance_contract_required" if `attendance_rate_pct` < 85.0
   d. `perkins_v_concentrator`: "yes" if `perkins_course_hours_completed` >= `district_policy.min_concentrator_hours`; else "no".
   e. `ferpa_directory_release_allowed`: "yes" if `ferpa_opt_out` is "no"; "no" if `ferpa_opt_out` is "yes".
   f. `iep_504_accommodations_verified`:
      - If `iep_504_plan` is "none", verified is "yes".
      - If `iep_504_plan` is "iep" or "504_plan", verified is "yes" if `accommodations_documented` is "yes", else "no".
   g. `competency_completion_rate_pct`: `round((competencies_mastered / total_required_competencies) * 100, 1)`.
   h. `overall_record_status`: "complete_and_compliant" if ALL of the following hold, otherwise "action_required":
      - `osha_10_compliant` == "compliant"
      - `attendance_status` == "satisfactory"
      - `iep_504_accommodations_verified` == "yes"
      - `competencies_mastered` == `total_required_competencies`
      - `safety_agreement_on_file` == "yes"
      - `emergency_contact_verified` == "yes"
4. `non_compliant_student_count`: count of students where `overall_record_status` is "action_required".
5. `program_perkins_concentrator_count`: count of students where `perkins_v_concentrator` is "yes".

## Traps & Edge Cases
- Preserve exact string capitalization and spacing.
- Rates are rounded to 1 decimal place (e.g. 91.7, 85.0).
- Output order in `records` must match input order of `student_records` exactly.

## Worked Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
Input:
{
  "course_id": "CTE-WELD-201",
  "term": "Spring 2026",
  "audit_date": "2026-03-15",
  "district_policy": {"min_concentrator_hours": 150},
  "student_records": [
    {
      "student_id": "STU-9801",
      "student_name": "Jordan Vance",
      "days_attended": 88,
      "total_possible_days": 90,
      "osha_10_status": "passed",
      "safety_agreement_on_file": "yes",
      "emergency_contact_verified": "yes",
      "iep_504_plan": "none",
      "accommodations_documented": "yes",
      "ferpa_opt_out": "no",
      "perkins_course_hours_completed": 165,
      "competencies_mastered": 12,
      "total_required_competencies": 12
    }
  ]
}
Output:
{
  "course_id": "CTE-WELD-201",
  "term": "Spring 2026",
  "audit_date": "2026-03-15",
  "total_enrolled": 1,
  "records": [
    {
      "student_id": "STU-9801",
      "student_name": "Jordan Vance",
      "osha_10_compliant": "compliant",
      "attendance_rate_pct": 97.8,
      "attendance_status": "satisfactory",
      "perkins_v_concentrator": "yes",
      "ferpa_directory_release_allowed": "yes",
      "iep_504_accommodations_verified": "yes",
      "competency_completion_rate_pct": 100.0,
      "overall_record_status": "complete_and_compliant"
    }
  ],
  "non_compliant_student_count": 0,
  "program_perkins_concentrator_count": 1
}
