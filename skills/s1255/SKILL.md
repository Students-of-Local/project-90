---
name: s1255
description: Perform general office duties (transcribe dictation, proofread correspondence, distribute or file official forms, schedule appointments) and return a structured JSON record.
---

# General Office Duties for Court and Municipal Clerks (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these four keys, in this order, and nothing else. No markdown fences, no prose.

{"transcription": {"speaker": <string>, "text": <string>}, "proofreading": [{"wrong": <string>, "correct": <string>}], "filings": [{"form_number": <string>, "action": <"distribute"|"file">, "destination": <string>}], "schedule": [{"client_name": <string>, "date": <YYYY-MM-DD>, "time": <HH:MM>}]}

## Steps

1. Transcription: copy the dictating speaker's name exactly (no title) into `speaker`. Copy the dictated text exactly, with original capitalization and punctuation, into `text`.
2. Proofreading: for each misspelled word in the letter, add one entry: `wrong` is the misspelled word as it appears, `correct` is the correct spelling. List them in the order they appear.
3. Filings: for each official form, copy the form number exactly. Set `action` to `distribute` if the input says distribute, send out, or hand out. Set `action` to `file` if the input says file, filed, or put away. Copy the destination exactly.
4. Schedule: for each appointment request, copy the client name exactly with original capitalization. Write the date as YYYY-MM-DD and the time as HH:MM in 24-hour form. Keep the order given in the input.
5. Check: four top-level keys, correct types, dates and times in the required format.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not change capitalization of names, such as `Harbor Supply Co`.
- Do not invent forms, errors or appointments that are not in the input.
- Dates must be YYYY-MM-DD, times must be HH:MM 24-hour.

## Examples

### Example 1
Input: Dictation by Dana Whitcombe: "Please confirm the hearing for Harbor Supply Co." Letter contains "hearng". Form CM-22 to be filed in Cabinet B. Appointment: Harbor Supply Co on 14 March 2026 at 9:30 AM.
Output:
{"transcription": {"speaker": "Dana Whitcombe", "text": "Please confirm the hearing for Harbor Supply Co."}, "proofreading": [{"wrong": "hearng", "correct": "hearing"}], "filings": [{"form_number": "CM-22", "action": "file", "destination": "Cabinet B"}], "schedule": [{"client_name": "Harbor Supply Co", "date": "2026-03-14", "time": "09:30"}]}
