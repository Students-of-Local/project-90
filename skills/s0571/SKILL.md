---
name: s0571
description: Write a structured clinical report record on a client, with attendance rate and required paperwork status.
---

# Clinical Report and Paperwork Record

A script (render.py) does the arithmetic and builds the final record. You only copy facts from the input. You never compute the attendance rate.

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"client_id": "<string>", "sessions_attended": <integer>, "sessions_scheduled": <integer>, "consent_form": "signed" or "missing", "intake_status": "complete" or "incomplete"}

Do not output attendance_rate. Do not output paperwork_complete.

## Steps

1. client_id: copy the client identifier character for character, with the original capitalization, digits and dashes (for example `C-0412`, `MH-24-575`). Do not add the word "Client". It may appear anywhere in the first line ("patient file K2695" gives `K2695`).
2. sessions_attended and sessions_scheduled (two plain integers). DO NOT COUNT LOG ROWS when a totals statement exists. Almost every input has one. Search the whole input for it first. It looks like one of these:
   - `Att 7 / Sched 14; att rate 50%.`  -> attended 7, scheduled 14
   - `Summary: 6 of 10 scheduled sessions attended, attendance 60%.`  -> attended 6, scheduled 10
   - `9 of 12 scheduled`, `3 attended, 8 scheduled`, "scheduled for 1 sessions and attended 1"
   Copy those two numbers exactly. The scheduled number is the bigger one (the total); attended is the number of sessions that were attended.
   Check: the stated percent should equal attended / scheduled (60% with 10 scheduled means 6 attended). If your numbers disagree with the stated percent, you miscounted: go back to the totals line and copy it.
   Only if there is NO totals statement at all: count rows. scheduled = number of rows (every row). attended = rows whose status is `attended` OR `present`. Rows saying no-show, cancelled, or cancelled by client are not attended.
   Remove thousands separators keeping every digit (`1,200` becomes `1200`).
3. consent_form: look only at the words about consent.
   - "signed" when it says "consent signed" or "consent on file".
   - "missing" when it says "consent missing" or "no consent" ("No consent on file" is "missing"), or when consent is not mentioned.
4. intake_status: look only at the words right after "intake". The consent words never change it.
   - "complete" only when the text says "intake complete" (even if consent is missing in the same sentence).
   - "incomplete" when it says "intake incomplete" or "intake pending", or intake is not mentioned.
   "intake incomplete" is NOT complete.
5. Check all five keys are present and the two counts are JSON numbers, not strings.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys not listed above (no attendance_rate).
- Do not write counts as strings.
- Do not change the case of client_id.
- Do not recount log rows when a totals line (`Att A / Sched S` or `Summary: A of S ...`) exists. Recounting gives wrong numbers.
- If you do count rows, `present` also counts as attended.
- Do not let "consent missing" turn "intake complete" into "incomplete".
- Ignore balances, PHQ-9 scores, due dates and "due within N days": they are not session counts.

## Examples

### Example 1
Input: Client C-0412. Attended 9 of 12 scheduled sessions. Consent signed. Intake complete.
Output: {"client_id": "C-0412", "sessions_attended": 9, "sessions_scheduled": 12, "consent_form": "signed", "intake_status": "complete"}

### Example 2
Input: Client C-0977. Attended 4 of 10 scheduled sessions. No consent on file. Intake pending.
Output: {"client_id": "C-0977", "sessions_attended": 4, "sessions_scheduled": 10, "consent_form": "missing", "intake_status": "incomplete"}

### Example 3
Input: Client Harbor Supply Co-7. 3 attended, 8 scheduled. Consent on file. Intake incomplete.
Output: {"client_id": "Harbor Supply Co-7", "sessions_attended": 3, "sessions_scheduled": 8, "consent_form": "signed", "intake_status": "incomplete"}

### Example 4 (log with Att / Sched line)
Input: MH-23-490 - outpatient session log, 3 Jun 2024 to 28 Sep 2024
3 Jun 2024; skills session; attended
16 Jul 2024; skills session; present
(more rows)
Att 14 / Sched 14; att rate 100%.
Front desk note - intake complete, consent missing.
Output: {"client_id": "MH-23-490", "sessions_attended": 14, "sessions_scheduled": 14, "consent_form": "missing", "intake_status": "complete"}

### Example 5 (log with no attendance)
Input: MH-25-414 - outpatient session log
#1 8 Jul 2024 individual CBT: no-show
#5 9 Aug 2024 individual CBT: cancelled by client
(more rows, 13 in total)
Att 0 / Sched 13; att rate 0 percent.
Front desk note - intake incomplete, no consent.
Output: {"client_id": "MH-25-414", "sessions_attended": 0, "sessions_scheduled": 13, "consent_form": "missing", "intake_status": "incomplete"}

### Example 6 (log with Summary line; many rows are `present` or cancelled, do not recount)
Input: Clinic scheduling export, client C-6450
Date; Type; Status
2024-04-13; individual therapy; attended
2024-04-20; individual therapy; cancelled by client
2024-04-28; individual therapy; present
(more rows, 10 in total)
Summary: 6 of 10 scheduled sessions attended, attendance 60%.
Records status for the chart: consent missing and intake complete.
Account balance: $1100.
Output: {"client_id": "C-6450", "sessions_attended": 6, "sessions_scheduled": 10, "consent_form": "missing", "intake_status": "complete"}

### Example 7 (Att / Sched line after a dashed list)
Input: C-5503 - outpatient session log
- 05/10/2024, no-show (skills session)
- 06/04/2024, attended (skills session)
(more rows, 14 in total)
Att 7 / Sched 14; att rate 50%.
Front desk note - intake pending, consent missing.
Output: {"client_id": "C-5503", "sessions_attended": 7, "sessions_scheduled": 14, "consent_form": "missing", "intake_status": "incomplete"}
