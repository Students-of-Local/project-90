---
name: s0943
description: Schedule a recreation facility use request against the facility's existing bookings for the same date and report booked or conflict.
---

# Schedule Recreation Facility Use (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:
{"facility": ..., "party": ..., "date": ..., "start_time": ..., "end_time": ..., "status": ...}

- facility: the facility name copied exactly from the input (no kind word added).
- party: the requesting party name copied exactly from the input.
- date: the requested date, YYYY-MM-DD.
- start_time: the requested start, HH:MM (24-hour).
- end_time: start_time plus duration, HH:MM (24-hour). If it passes midnight, write 23:59.
- status: "booked" if the requested interval overlaps NO existing booking; "conflict" if it overlaps at least one.

No markdown fences. No extra prose.

## Steps

1. Copy the facility name and party name exactly as written (keep capitalization).
2. Take the requested date as written.
3. Read start_time and duration_minutes. end_time = start_time + duration_minutes (add minutes to the clock; keep it HH:MM).
4. For each existing booking, compare intervals. Two intervals overlap when request_start < booking_end AND booking_start < request_end. Touching at an endpoint (one ends at 10:00, the other starts at 10:00) is NOT an overlap.
5. If any booking overlaps, status = "conflict"; otherwise status = "booked".
6. Remove commas from any numbers. Keep every digit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not treat an endpoint touch as a conflict.
- Do not add the facility kind to the facility name.
- Do not report "conflict" for a booking on a different date.

## Examples

### Example 1
Input facts: facility Pinecrest Court (tennis court), party Ilse Varga, date 2026-04-11, start 10:00, duration 60; bookings: Dorn Achebe 09:30-10:30.
Output:
{"facility": "Pinecrest Court", "party": "Ilse Varga", "date": "2026-04-11", "start_time": "10:00", "end_time": "11:00", "status": "conflict"}

### Example 2
Input facts: facility Harbor Green (golf course), party Mo Thessaly, date 2026-06-02, start 08:00, duration 90; bookings: Rena Pell 09:30-11:00.
Output:
{"facility": "Harbor Green", "party": "Mo Thessaly", "date": "2026-06-02", "start_time": "08:00", "end_time": "09:30", "status": "booked"}
