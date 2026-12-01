---
name: s0055
description: Schedule a research subject's protocol visits into dates and times that respect visit windows, durations, and existing bookings, returning JSON.
---

# Schedule Clinical Research Subjects (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no markdown fences, no prose:

{"subject_id": "<id>", "scheduled_visits": [{"visit": "<name>", "date": "YYYY-MM-DD", "start": "HH:MM", "end": "HH:MM", "location": "<site>"}]}

One entry per protocol visit, in protocol order.

## Steps

1. Read the subject id, the visit list, and the existing bookings.
2. For each visit, note its target day (day offset from Day 0 or from the prior visit), its allowed window (days before and after target), and its duration in minutes.
3. Pick the earliest date inside the window that is not a Sunday and has no conflict.
4. Compute end = start + duration. Use 24-hour HH:MM.
5. A conflict is any existing booking for the same subject or same location that overlaps [start, end). If it conflicts, move to the next free slot inside the window.
6. Keep visits in protocol order; each later visit must come after the earlier one.
7. Check every constraint before answering (see the checker).

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent visits that are not in the protocol.
- Do not schedule outside the allowed window.
- Do not double-book a location or subject.
- Do not write dates in any format other than YYYY-MM-DD.

## Examples

### Example 1
Input: subject S-07, visit "Screening" target Day 0 window 0 days, 60 min, location Clinic A, no bookings, Day 0 = 2024-03-04.
Output: {"subject_id": "S-07", "scheduled_visits": [{"visit": "Screening", "date": "2024-03-04", "start": "09:00", "end": "10:00", "location": "Clinic A"}]}
