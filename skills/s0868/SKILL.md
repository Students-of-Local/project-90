---
name: s0868
description: Return a dictated medical report as a structured packet ready for physician review and signature.
---

# Return Dictated Report for Physician Signature

## Output Format

Output exactly one JSON object with these keys, in this order, and nothing else. No code fences, no prose.

{"patient_name": "...", "record_number": "...", "encounter_date": "YYYY-MM-DD", "physician_name": "...", "report_type": "...", "report_text": "...", "delivery_channel": "...", "status": "pending_signature"}

## Input layouts

A (pipe header, 3+ lines):
`NAME | MRN ID | Encounter DATE | Dr. DOCTOR`
`Dictated <type phrase>. Delivery: <delivery phrase>.`
`<body text>` (may be several sentences or several lines)
The first two lines are header. report_text is EVERYTHING from the third line onward. Never include the "Dictated ... Delivery: ..." line.

B (sentence):
`Dictation for NAME, record ID, seen DATE by Dr. DOCTOR. This is a <type phrase>. Return via <delivery phrase>. Body: <body text>`
report_text is ALL the text after "Body: " to the very end.

If the header order differs, still find each fact by its label: name, record/MRN id, date, "Dr.", type phrase, delivery phrase.

## Steps

1. patient_name: copy the name from THIS input, character for character, same capitalization, no titles (Mr., Ms., Mrs.). Never reuse a name from the examples.
2. record_number: copy the ID from THIS input (like K-12345), without the word "MRN" or "record". Keep every character, letter and digit and dash.
3. encounter_date: the date of THIS input as YYYY-MM-DD. Slashed dates are month/day/year: 02/11/2026 -> 2026-02-11. Written dates: "March 9, 2025" -> 2025-03-09. Pad month and day to 2 digits.
4. physician_name: the name after "Dr.", without "Dr." and without the trailing period of the sentence. Keep capitalization.
5. report_type: decide ONLY from the type phrase ("Dictated ..." / "This is a ..."), NEVER from the body text (the body may mention other words like discharge or imaging):
   - operative: operative report, op note, procedure performed
   - discharge_summary: discharge summary, discharged
   - consultation: consultation, consult
   - progress_note: progress note, follow-up visit
   - radiology: radiology, imaging study, x-ray report
6. report_text: the body only, copied exactly (same punctuation, numbers, capitalization, every sentence), no header text, no "Delivery" sentence, no "Dictated" sentence. Do not shorten, fix, or reword it.
7. delivery_channel from the delivery phrase only:
   - printed: print copy, paper copy, printed
   - electronic: electronic, EHR, secure message
8. status is always "pending_signature".

## Traps

- No ``` fences, no extra fields, no missing fields.
- Do not copy any value from the examples below; every value comes from the current input.
- Do not put the "Dictated ..." line, "Delivery: ..." or "Return via ..." in report_text.
- "op note" is operative, not progress_note. "follow-up visit" is progress_note.
- "secure message" and "EHR" are electronic; "print copy" and "paper copy" are printed.
- Do not change capitalization of names or text (e.g. "Harbor Supply Co" stays "Harbor Supply Co", even at the start of a sentence).
- Keep every digit of numbers in the body (e.g. 233,000 stays exactly as written in report_text).

## Examples

### Example 1
Input:
Jonas Whitfield | MRN P-90214 | Encounter 2025-03-09 | Dr. Mira Okafor
Dictated follow-up visit. Delivery: secure message.
Pain improved. Continue therapy.
Output:
{"patient_name": "Jonas Whitfield", "record_number": "P-90214", "encounter_date": "2025-03-09", "physician_name": "Mira Okafor", "report_type": "progress_note", "report_text": "Pain improved. Continue therapy.", "delivery_channel": "electronic", "status": "pending_signature"}

### Example 2
Input:
Dictation for Anna Lee Harbor, record Z-30415, seen 2024-12-01 by Dr. Paul Dray. This is a op note. Return via paper copy. Body: Procedure performed: appendectomy. No complications.
Output:
{"patient_name": "Anna Lee Harbor", "record_number": "Z-30415", "encounter_date": "2024-12-01", "physician_name": "Paul Dray", "report_type": "operative", "report_text": "Procedure performed: appendectomy. No complications.", "delivery_channel": "printed", "status": "pending_signature"}

### Example 3
Input:
Harbor Supply Co | MRN R-5521 | Encounter 07/04/2025 | Dr. Lena Ortiz
Dictated imaging study. Delivery: EHR.
Chest clear. Patient was discharged earlier.
Output:
{"patient_name": "Harbor Supply Co", "record_number": "R-5521", "encounter_date": "2025-07-04", "physician_name": "Lena Ortiz", "report_type": "radiology", "report_text": "Chest clear. Patient was discharged earlier.", "delivery_channel": "electronic", "status": "pending_signature"}
