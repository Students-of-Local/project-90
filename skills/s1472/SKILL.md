---
name: s1472
description: Document and prepare reports of accidents, unscheduled stops, or delays from a railroad dispatch log excerpt.
---

# Railroad Incident Report (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"kind": ..., "yard": ..., "train_symbol": ..., "date": ..., "duration_minutes": ..., "delay_minutes": ..., "report_summary": ...}

No markdown fences. No extra prose.

## Steps

1. Find the incident kind. Use the exact word in the log: accident, unscheduled stop, or delay.
2. Copy the yard name exactly, with its original capitalization (e.g. `Harbor Yard`).
3. Copy the train symbol exactly (e.g. `K-412`).
4. Write the date as YYYY-MM-DD.
5. Duration in minutes is the number of whole minutes from start to end. Remove any thousands separators.
6. delay_minutes is the minutes between scheduled departure and actual departure. If actual is not later than scheduled, use 0.
7. report_summary is one of the three fixed strings matching kind.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent fields.
- Do not change the capitalization of the yard name.
- Keep every digit when removing commas.

## Examples

### Example 1
Input: Delay logged at Harbor Yard, train K-412, 2026-03-14, scheduled 09:00, departed 10:05, incident 09:10 to 10:05.
Output:
{"kind": "delay", "yard": "Harbor Yard", "train_symbol": "K-412", "date": "2026-03-14", "duration_minutes": 55, "delay_minutes": 65, "report_summary": "Delay report prepared."}
