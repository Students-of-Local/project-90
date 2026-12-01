---
name: s0822
description: Turn a scheduling request for an MRI research subject or clinical patient into a structured appointment record.
---

# MRI Appointment Scheduling (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, with exactly these keys:

{"subject_id": "...", "subject_type": "research|clinical", "date": "YYYY-MM-DD", "start_time": "HH:MM", "duration_minutes": 45, "scanner": "scanner_a|scanner_b"}

No markdown fences. No extra prose.

## Steps

1. Find the subject identifier and copy it exactly.
2. Decide subject_type: "research" if the text says research subject or study participant; "clinical" if it says clinical patient or patient.
3. Copy the date as YYYY-MM-DD.
4. Copy the start time as HH:MM (24-hour).
5. Copy the duration as an integer number of minutes.
6. Decide scanner: "scanner_a" if the text says scanner A; "scanner_b" if it says scanner B.
7. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the skeleton.
- Do not write the duration as a string.
- Do not change the subject identifier.

## Examples

### Example 1
Input: Research subject SUBJ-114 requests 2024-05-07 at 09:30 for 45 minutes on scanner A.
Output: {"subject_id": "SUBJ-114", "subject_type": "research", "date": "2024-05-07", "start_time": "09:30", "duration_minutes": 45, "scanner": "scanner_a"}

### Example 2
Input: Clinical patient PT-902 booked 2024-06-01 at 14:00, 30 minutes, scanner B.
Output: {"subject_id": "PT-902", "subject_type": "clinical", "date": "2024-06-01", "start_time": "14:00", "duration_minutes": 30, "scanner": "scanner_b"}
