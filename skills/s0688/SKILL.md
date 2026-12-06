---
name: s0688
description: Audit CTE secondary student records for state reporting compliance, competency certification, and required retention schedule.
---

# CTE Student Records Compliance Audit

Process CTE student records according to state/district compliance rules.

## Output Format
Return ONLY a valid JSON object matching this schema. No markdown fences, no explanatory text:
{"course_id": "<from input>", "audited_roster": [{"student_id": "<from input>", "student_name": "<from input>", "attendance_rate_pct": 0.0, "hours_earned": 0.0, "attendance_status": "satisfactory" | "chronic_absenteeism" | "truancy_warning", "competency_status": "mastered" | "in_progress" | "not_proficient", "record_compliance": "compliant" | "action_required"}], "summary": {"total_enrolled": 0, "fully_compliant_count": 0, "industry_cert_eligible_count": 0, "retention_disposition": "archive_5_years" | "archive_7_years" | "permanent_transcript_archive", "audit_outcome": "certified" | "conditional" | "non_compliant"}}

## Rules & Calculations
1. Attendance Rate: `attendance_rate_pct = round((attended_hours / required_hours) * 100, 1)`
2. Hours Earned: `hours_earned = round(attended_hours + (make_up_hours if make_up_approved == 'yes' else 0.0), 1)`
3. Attendance Status:
   - If `attendance_rate_pct >= 90.0`: `satisfactory`
   - Else if `attendance_rate_pct >= 85.0`: `chronic_absenteeism`
   - Else: `truancy_warning`
4. Competency Status:
   - If `skills_assessed >= skills_required` AND `competency_score_pct >= 80.0`: `mastered`
   - Else if `competency_score_pct >= 60.0`: `in_progress`
   - Else: `not_proficient`
5. Record Compliance:
   - `compliant` if `safety_agreement_on_file == 'yes'` AND `parent_consent_on_file == 'yes'` AND `hours_earned >= required_hours` AND `competency_status == 'mastered'`
   - Otherwise `action_required`
6. Summary Calculations:
   - `total_enrolled`: length of roster
   - `fully_compliant_count`: count of students where `record_compliance == 'compliant'`
   - `industry_cert_eligible_count`: count where `competency_status == 'mastered'` AND `hours_earned >= required_hours` AND `safety_agreement_on_file == 'yes'`
   - `retention_disposition`:
     - If `program_type == 'health_science'`: `archive_7_years`
     - Else if `program_type == 'industrial_trades'`: `permanent_transcript_archive`
     - Else (`agricultural_tech`): `archive_5_years`
   - `audit_outcome`:
     - If `fully_compliant_count == total_enrolled`: `certified`
     - Else if `fully_compliant_count >= total_enrolled / 2`: `conditional`
     - Else: `non_compliant`

## EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)
Input:
Course: CTE-101, Program: agricultural_tech, Required Hours: 120.0, Required Skills: 10
Students:
- ID: S01, Name: Jane Doe, Attended: 110.0, Make-up: 10.0 (approved: yes), Skills Assessed: 10, Score: 85.0%, Safety: yes, Consent: yes
Output:
{"course_id": "CTE-101", "audited_roster": [{"student_id": "S01", "student_name": "Jane Doe", "attendance_rate_pct": 91.7, "hours_earned": 120.0, "attendance_status": "satisfactory", "competency_status": "mastered", "record_compliance": "compliant"}], "summary": {"total_enrolled": 1, "fully_compliant_count": 1, "industry_cert_eligible_count": 1, "retention_disposition": "archive_5_years", "audit_outcome": "certified"}}
