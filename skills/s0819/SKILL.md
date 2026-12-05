---
name: s0819
description: Maintain dental patient recall system by determining recall intervals, due dates, contact actions, and recall roster.
---

# Dental Patient Recall Maintenance (Project 90, <= 3B Tier)

Maintain a dental hygiene patient recall system by computing recall intervals, due dates, recall actions, and roster metrics.

## Output Format
Return only raw JSON matching the schema with no markdown fences, no formatting backticks, and no extra commentary:
{
  "office_id": "...",
  "as_of_date": "YYYY-MM-DD",
  "patients": [
    {
      "patient_id": "...",
      "patient_name": "...",
      "recall_interval_months": 6,
      "due_date": "YYYY-MM-DD",
      "recall_status": "due",
      "contact_action": "send_sms"
    }
  ],
  "total_patients": 1,
  "patients_due_or_overdue": 1,
  "immediate_contact_count": 1
}

## Rules and Steps

1. Copy `office_id` and `as_of_date` exactly from the input.
2. Process each patient in the exact order given in `patients`:
   - Copy `patient_id` and `patient_name` exactly.
   - **Recall Interval Calculation**:
     * Base interval is determined by `periodontal_status`:
       - `healthy`: 6 months
       - `gingivitis`: 6 months
       - `perio_maintenance`: 3 months
     * Risk adjustment: If `caries_risk` is `high` AND base interval is 6 months, change interval to 4 months.
     * Otherwise (if caries_risk is `low` or `moderate`, or if base is already 3 months), interval stays base interval.
     * Output `recall_interval_months` as an integer (3, 4, or 6).
   - **Due Date Calculation**:
     * `due_date = last_visit_date + recall_interval_months` (calendar month addition).
     * Adding $M$ months to `YYYY-MM-DD`: new year = $Y + (M_{orig} + M - 1) // 12$, new month = $((M_{orig} + M - 1) \% 12) + 1$.
     * Day capping: If the resulting month has fewer days than $D$, clamp $D$ to the last day of the new month (e.g., Aug 31 + 6 months -> Feb 28, or Feb 29 in a leap year).
   - **Recall Status**:
     * Compare `due_date` with `as_of_date`:
       - If `due_date > as_of_date`: `recall_status` = `upcoming`
       - If `due_date == as_of_date`: `recall_status` = `due`
       - If `due_date < as_of_date`: `recall_status` = `overdue`
   - **Contact Action**:
     * If `recall_status` is `upcoming`:
       - If `scheduled_appointment` is `yes`: `none`
       - If `scheduled_appointment` is `no`:
         * If `due_date` is within 30 days of `as_of_date` (i.e. $0 < \text{due\_date} - \text{as\_of\_date} \le 30$ days): `send_reminder`
         * Otherwise (> 30 days): `none`
     * If `recall_status` is `due`:
       - If `scheduled_appointment` is `yes`: `none`
       - If `scheduled_appointment` is `no`: use `preferred_contact`:
         * If `sms`: `send_sms`
         * If `call`: `phone_call`
         * If `email`: `send_email`
         * If `mail`: `send_postcard`
     * If `recall_status` is `overdue`:
       - If `scheduled_appointment` is `yes`: `none`
       - If `scheduled_appointment` is `no`:
         * If overdue by $\le 60$ days (i.e. $1 \le \text{as\_of\_date} - \text{due\_date} \le 60$): use `preferred_contact` (`send_sms`, `phone_call`, `send_email`, `send_postcard`).
         * If overdue by $> 60$ days: `escalate_phone_call`
3. Compute summary statistics:
   - `total_patients`: total number of patients in the list.
   - `patients_due_or_overdue`: count of patients whose `recall_status` is `due` or `overdue`.
   - `immediate_contact_count`: count of patients whose `contact_action` is NOT `none`.

## Traps & Edge Cases
- Never use markdown code blocks or quotes around the JSON output.
- Do not alter name capitalization or patient ID formatting.
- For leap years: 2024, 2028 are leap years (Feb has 29 days). 2025, 2026, 2027 have 28 days in Feb.

## Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
Input:
{
  "office_id": "CLINIC-401",
  "as_of_date": "2025-10-15",
  "patients": [
    {
      "patient_id": "P-101",
      "patient_name": "Eleanor Vance",
      "last_visit_date": "2025-04-15",
      "periodontal_status": "healthy",
      "caries_risk": "low",
      "preferred_contact": "sms",
      "scheduled_appointment": "no"
    }
  ]
}
Output:
{"office_id": "CLINIC-401", "as_of_date": "2025-10-15", "patients": [{"patient_id": "P-101", "patient_name": "Eleanor Vance", "recall_interval_months": 6, "due_date": "2025-10-15", "recall_status": "due", "contact_action": "send_sms"}], "total_patients": 1, "patients_due_or_overdue": 1, "immediate_contact_count": 1}
