---
name: s0571
description: Write a structured client report and maintain required paperwork entries from a clinical record packet.
---

# Client Report and Paperwork (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys in this order, and no prose or markdown fences:

{"client_id": "...", "report_period_start": "YYYY-MM-DD", "report_period_end": "YYYY-MM-DD", "sessions_attended": 0, "sessions_missed": 0, "diagnosis_status": "active|resolved|under_review", "treatment_status": "on_track|needs_revision|discharge_planned", "paperwork_entries": [{"form_type": "...", "status": "complete|pending|overdue", "due_date": "YYYY-MM-DD"}]}

## Steps

1. Copy client_id exactly as written in the record header, with its original capitalization.
2. Copy period_start and period_end as YYYY-MM-DD.
3. sessions_missed = the number of scheduled sessions the client missed, as stated.
4. sessions_attended = scheduled sessions minus sessions missed. Do not count missed sessions as attended.
5. diagnosis_status: use the exact cue phrase. "resolved" holds only when the record says the diagnosis is resolved or no longer meets criteria.
6. treatment_status: use the exact cue phrase. "discharge_planned" holds only when discharge or termination is scheduled.
7. For each required form in the record, add one paperwork_entries item. Keep every form, in record order. Do not drop overdue or pending items.
8. Copy form_type, status and due_date exactly. Remove any thousands separators from numbers; keep every digit.
9. Check that every key is present and that no extra keys appear.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the template.
- Do not change the capitalization of client_id.
- Do not count a missed session as attended.
- Do not drop a form because it is overdue or pending.

## Examples

### Example 1
Input: Client CL-40721 reviewed from 2026-01-05 to 2026-02-06. Scheduled 6 sessions, missed 1. Diagnosis active. Progressing as planned. Progress note completed, due 2026-02-06. Billing record overdue, due 2026-01-31.
Output:
{"client_id": "CL-40721", "report_period_start": "2026-01-05", "report_period_end": "2026-02-06", "sessions_attended": 5, "sessions_missed": 1, "diagnosis_status": "active", "treatment_status": "on_track", "paperwork_entries": [{"form_type": "progress_note", "status": "complete", "due_date": "2026-02-06"}, {"form_type": "billing_record", "status": "overdue", "due_date": "2026-01-31"}]}
