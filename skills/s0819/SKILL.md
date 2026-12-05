---
name: s0819
description: Update a dental hygiene recall list - due date, days overdue, status and next contact action for every patient - and answer as one JSON object.
---

# Maintain Patient Recall System (Project 90, <= 3B Tier)

Input: a recall report with a report date and one row per patient (last hygiene visit, recall type, appointment, reminders sent).
Output: ONE JSON object. No markdown fences, no extra words.

## Output Format

{"patients": [
  {"patient_name": "...", "interval_months": 6, "due_date": "YYYY-MM-DD", "days_overdue": 0, "status": "...", "action": "..."}
]}

One record per patient row, in the same order as the report. Keys exactly as shown.

## Steps (do them for each patient, in order)

1. Copy patient_name character for character (keep capitals and hyphens).
2. Interval from the recall type (this table only):
   - adult prophy / 6-month prophy -> 6
   - perio maintenance -> 3
   - high caries risk / 4-month recall -> 4
   - annual exam only / 12-month recall -> 12
3. due_date = last visit date + interval months. Same day number, month moves forward.
   If that month is too short, use its last day (2023-08-31 + 6 months -> 2024-02-29 in a leap year, 2025-02-28 otherwise).
   Write YYYY-MM-DD with zero padding.
4. days_overdue (count real calendar days):
   - If the patient already has an appointment booked -> 0.
   - Else if due_date is after the report date or equal to it -> 0.
   - Else days_overdue = number of days from due_date to report date.
5. status (use the FIRST rule that matches):
   - appointment booked -> "scheduled"
   - days_overdue more than 365 -> "inactive"  (366 or more)
   - days_overdue 1 to 365 -> "overdue"
   - due_date is 0 to 30 days AFTER the report date (due today counts) -> "due_soon"
   - otherwise -> "not_due"
   Note: "inactive" means more than a year past due, not that the patient said so.
6. action:
   - scheduled -> "no_action"
   - not_due -> "no_action"
   - due_soon -> "send_reminder"
   - overdue and reminders sent 0 -> "send_reminder"
   - overdue and reminders sent 1 -> "phone_call"
   - overdue and reminders sent 2 or more -> "send_final_letter"
   - inactive -> "move_to_inactive"
7. Check: one record per row, status and action match the rules, days_overdue is a whole number, due_date has 3 parts.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not change a name's spelling or case. Do not add a title or chart number.
- Do not count days from the last visit; count from the DUE date.
- A booked patient is always "scheduled", days_overdue 0, even if the due date has passed.
- Reminders sent only matters for status overdue.
- Do not skip or reorder patients.

## Example

Input:
Recall report run 2025-06-10
Patient | Last hygiene visit | Recall type | Next appt | Reminders sent
Dana Whitfield | 2025-01-15 | Perio maintenance | none | 0
Tom Reyes | 2024-11-30 | Adult prophy | booked 2025-06-20 | 0
Priya Nandakumar | 2023-02-28 | Adult prophy | none | 3
Lee Park | 2025-04-02 | Annual exam only | none | 0

Work:
- Dana: 3 months -> 2025-04-15. Report 2025-06-10 is 56 days later -> overdue, 0 reminders -> send_reminder.
- Tom: 6 months -> 2025-05-30. Appointment booked -> scheduled, 0, no_action.
- Priya: 6 months -> 2023-08-28. 652 days before report date -> more than 365 -> inactive, move_to_inactive.
- Lee: 12 months -> 2026-04-02. Far in the future -> not_due, no_action.

Output:
{"patients": [{"patient_name": "Dana Whitfield", "interval_months": 3, "due_date": "2025-04-15", "days_overdue": 56, "status": "overdue", "action": "send_reminder"}, {"patient_name": "Tom Reyes", "interval_months": 6, "due_date": "2025-05-30", "days_overdue": 0, "status": "scheduled", "action": "no_action"}, {"patient_name": "Priya Nandakumar", "interval_months": 6, "due_date": "2023-08-28", "days_overdue": 652, "status": "inactive", "action": "move_to_inactive"}, {"patient_name": "Lee Park", "interval_months": 12, "due_date": "2026-04-02", "days_overdue": 0, "status": "not_due", "action": "no_action"}]}

## Second mini example (due soon, month end)

Report date 2025-03-03. Harbor Vance, last visit 2024-08-31, High caries risk, no appt, 1 reminder.
4 months -> 2024-12-31. 62 days before 2025-03-03 -> overdue, 1 reminder -> phone_call.
Maria Okafor-Lind, last visit 2024-09-30, Adult prophy, no appt, 2 reminders: 6 months -> 2025-03-30; 27 days after report -> due_soon, send_reminder, days_overdue 0.
