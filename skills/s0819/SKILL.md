---
name: s0819
description: Maintain dental hygienist patient recall schedules by determining recall intervals, calculating due dates, and assigning contact actions.
---

# Dental Hygiene Patient Recall Maintenance (Project 90, <= 3B Tier)

## Output Format

Emit a single JSON object. No markdown fences, no surrounding prose.
```json
{"clinic_name":"...","as_of_date":"YYYY-MM-DD","total_patients_reviewed":0,"scheduled_recalls":0,"overdue_count":0,"patients":[{"patient_id":"...","patient_name":"...","recall_interval_months":0,"recall_due_date":"YYYY-MM-DD","status":"due_soon","action":"send_email_reminder"}]}
```

## Rules

1. Copy `clinic_name`, `as_of_date`, `patient_id`, and `patient_name` strictly from the input character-for-character, preserving exact case and spacing.
2. **Recall Interval Rule** (months):
   - Periodontal maintenance or high caries risk: 3 months.
   - Moderate gingivitis, orthodontic appliances, or moderate caries risk: 4 months.
   - Routine / low risk adult prophylaxis: 6 months.
   - Pediatric low risk with caries-free history: 12 months.
3. **Recall Due Date Calculation**:
   - Add `recall_interval_months` to `last_visit_date` (format YYYY-MM-DD).
   - Calculate year and month: `new_month = ((old_month - 1 + interval) % 12) + 1`, `new_year = old_year + ((old_month - 1 + interval) // 12)`.
   - Keep the same day of the month. If the day exceeds the maximum days in `new_month` (e.g. leap years or 30-day months), cap day at the month's last valid day.
4. **Status Determination** (compare `recall_due_date` to `as_of_date`):
   - If `recall_due_date < as_of_date`: `overdue`
   - If `recall_due_date >= as_of_date` and `(recall_due_date - as_of_date) <= 30 days`: `due_soon`
   - If `(recall_due_date - as_of_date) > 30 days`: `scheduled`
5. **Action Determination**:
   - If `status == "overdue"` and preferred contact is "phone": `call_patient`
   - If `status == "overdue"` and preferred contact is "email": `send_overdue_email`
   - If `status == "overdue"` and preferred contact is "mail": `send_overdue_postcard`
   - If `status == "due_soon"` and preferred contact is "phone": `call_to_schedule`
   - If `status == "due_soon"` and preferred contact is "email": `send_email_reminder`
   - If `status == "due_soon"` and preferred contact is "mail": `send_postcard_reminder`
   - If `status == "scheduled"`: `none`
6. **Summary Counts**:
   - `total_patients_reviewed`: total count of patient records.
   - `scheduled_recalls`: number of patients where `status == "scheduled"`.
   - `overdue_count`: number of patients where `status == "overdue"`.

## Example

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input:
Clinic: Oak Ridge Dental Arts
Review Date: 2026-05-15
Patients:
- ID: P-101 | Name: John Miller | Last Visit: 2026-02-15 | Risk: perio_maintenance (3m) | Contact: phone
- ID: P-102 | Name: Alice Stone | Last Visit: 2025-10-10 | Risk: routine_adult (6m) | Contact: email

Output:
{"clinic_name":"Oak Ridge Dental Arts","as_of_date":"2026-05-15","total_patients_reviewed":2,"scheduled_recalls":0,"overdue_count":1,"patients":[{"patient_id":"P-101","patient_name":"John Miller","recall_interval_months":3,"recall_due_date":"2026-05-15","status":"due_soon","action":"call_to_schedule"},{"patient_id":"P-102","patient_name":"Alice Stone","recall_interval_months":6,"recall_due_date":"2026-04-10","status":"overdue","action":"send_overdue_email"}]}
