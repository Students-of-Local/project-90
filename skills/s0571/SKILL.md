---
name: s0571
description: Write a structured clinical report record on a client, with attendance rate and required paperwork status.
---

# Clinical Report and Paperwork Record (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"client_id": "<string>", "attendance_rate": <number 0-100>, "consent_form": "signed" or "missing", "intake_status": "complete" or "incomplete", "paperwork_complete": true or false}

## Steps

1. Find the client identifier in the input and copy it exactly.
2. Find sessions attended and sessions scheduled.
3. Compute attendance_rate = attended / scheduled * 100, rounded to one decimal place.
4. Read consent status: "consent signed" or "consent on file" gives "signed"; otherwise "missing".
5. Read intake status: "intake complete" gives "complete"; otherwise "incomplete".
6. paperwork_complete is true only if consent_form is "signed" and intake_status is "complete".
7. Check every key is present and every type matches before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys not listed above.
- Do not write "75" as a string; attendance_rate is a JSON number.
- Do not write true as "true".

## Examples

### Example 1
Input: Client C-0412. Attended 9 of 12 scheduled sessions. Consent signed. Intake complete.
Output: {"client_id": "C-0412", "attendance_rate": 75.0, "consent_form": "signed", "intake_status": "complete", "paperwork_complete": true}

### Example 2
Input: Client C-0977. Attended 4 of 10 scheduled sessions. No consent on file. Intake pending.
Output: {"client_id": "C-0977", "attendance_rate": 40.0, "consent_form": "missing", "intake_status": "incomplete", "paperwork_complete": false}
