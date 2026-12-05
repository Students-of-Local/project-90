---
name: s0571
description: Write a structured clinical report and paperwork status record from a client case packet.
---

# Clinical Report and Paperwork (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:
client_name, report_date, presenting_concern, assessment_score, risk_level, session_count, paperwork.

`paperwork` is an array with one object per form, in the order the packet lists them. Each object has form_name and status.

No markdown fences. No prose outside the JSON.

## Steps

1. Copy client_name exactly as written in the intake note, keeping the original capitalization.
2. Copy presenting_concern exactly as written.
3. Set report_date to the date given for the report, formatted YYYY-MM-DD.
4. Set assessment_score to the total score as an integer. Remove thousands separators but keep every digit.
5. Set risk_level to low, moderate, or high. Use the exact label named in the packet ("risk moderate" gives moderate).
6. Set session_count to the number of sessions logged, as an integer.
7. For each form in packet order, set status: complete if signed or filed, pending if awaiting, missing if not on file.
8. Check every field before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of client_name or presenting_concern.
- Do not drop digits when removing commas from the score.
- Do not reorder the forms.
- Do not invent forms that are not in the packet.

## Examples

### Example 1
Input: Intake for Doran Quist. Report date 2026-02-11. Presenting concern: persistent low mood. Assessment total 1,018. Risk moderate. Sessions logged: 6. Forms: Informed Consent signed; Release of Information awaiting; Treatment Plan not on file.
Output:
{"client_name": "Doran Quist", "report_date": "2026-02-11", "presenting_concern": "persistent low mood", "assessment_score": 1018, "risk_level": "moderate", "session_count": 6, "paperwork": [{"form_name": "Informed Consent", "status": "complete"}, {"form_name": "Release of Information", "status": "pending"}, {"form_name": "Treatment Plan", "status": "missing"}]}
