---
name: s0943
description: Schedule one day of requests for a recreation facility (golf course, tennis court, bowling alley, softball diamond) and answer with one JSON object.
---

# Facility Booking Scheduler (Project 90, <= 3B Tier)

The input is a booking sheet for ONE facility on ONE day: opening hours, the longest booking allowed, bookings already on the books, and new requests in the order received. Decide each request. Answer with JSON only.

## Output Format

One JSON object. No ``` fences, no extra words. Keys in this order:

{"schedule_date":"YYYY-MM-DD","facility_name":"...","facility_type":"...","decisions":[{"request_id":"...","decision":"...","end_hour":0}],"free_hours_left":0}

- schedule_date: the date on the sheet, written YYYY-MM-DD.
- facility_name: copy character for character, same capitalization (for example `Harbor Lanes Bowling Alley`).
- facility_type: exactly one of `golf_course`, `tennis_court`, `bowling_alley`, `softball_diamond`. Pick by the word on the sheet: golf, tennis, bowling, softball.
- decisions: one entry for EVERY request, in the same order as listed. request_id copied exactly (`R-101`).
- end_hour and free_hours_left are plain whole numbers (no quotes, no units).

## Step 1: Turn every time into an hour number (24-hour clock)

- `14:00` is 14. `08:00` is 8. `22:00` is 22. Use the number before the colon.
- If the sheet uses AM/PM: `2:00 PM` is 14, `9:00 AM` is 9, `12:00 PM` is 12, `12:00 AM` is 0 (as a close time, midnight is 24).
- A range `10:00-13:00` means start 10, end 13.
- A length `2 hrs`, `2 hours`, `2h` is 2.

## Step 2: Read the facility rules

- open = opening hour, close = closing hour, max = longest booking in hours.
- Make a BUSY list from the existing bookings: each one is (start, end).
- Existing bookings may be listed out of time order. Use them all.

## Step 3: Decide each request, IN THE ORDER LISTED (not by time of day)

For each request: start = requested start hour, hours = requested length, end = start + hours. Write end in the output no matter what the decision is. Then test in this order and stop at the first that applies:

1. `rejected_outside_hours` if start < open OR end > close. (Ending exactly at close is fine. Starting exactly at open is fine.)
2. `rejected_over_limit` if hours > max. (Exactly max is fine.)
3. `rejected_conflict` if it overlaps ANY entry in the BUSY list. Overlap means: start < busy_end AND busy_start < end. Touching is NOT overlap: a booking that ends at 13 and one that starts at 13 do not conflict.
4. Otherwise `confirmed`. Then ADD (start, end) to the BUSY list, so later requests are checked against it.

A rejected request is NOT added to the BUSY list. It blocks nobody.
Note: the label `confirmed` only means placed on the schedule. The words `rejected_...` give the first reason that failed, in the order above.

## Step 4: free_hours_left

free_hours_left = (close - open) - (hours of all existing bookings) - (hours of all confirmed requests).
Hours of a booking = end - start. If the result is below 0 write 0.

## Traps (Do Not Do These)

- Do not reorder requests. Do not sort by start time. First listed is checked first.
- Do not skip a request or add one. The count of decisions equals the count of requests.
- Do not treat touching times (end 13, start 13) as a conflict.
- Do not add rejected requests to the BUSY list.
- Do not put units (`hrs`, `:00`) in numbers. `"end_hour":14`, not `"14:00"`.
- Do not change the case or spelling of names and ids.
- Do not wrap the answer in ``` fences.

## Example

Input:
```
RIVERBEND PARKS - FACILITY BOOKING SHEET
Facility: Harbor Lanes Bowling Alley
Date: 2026-07-18
Hours: open 10:00, close 22:00. Longest booking: 3 hours.

Already booked:
- Youth Night 18:00-20:00
- Senior League 10:00-13:00

Requests (in order received):
R-101 | Maple Street Church | 12:00 | 2 hrs
R-102 | Dunn Family | 13:00 | 2 hrs
R-103 | Oak Co Staff | 14:00 | 3 hrs
R-104 | Lee Scouts | 20:00 | 3 hrs
R-105 | Ridge Club | 15:00 | 4 hrs
R-106 | Pat Team | 15:00 | 3 hrs
```

Work:
- open 10, close 22, max 3. BUSY = (18,20), (10,13). Existing hours = 2 + 3 = 5.
- R-101: 12 to 14. Inside hours, 2 <= 3. Overlaps (10,13) because 12 < 13 and 10 < 14. rejected_conflict.
- R-102: 13 to 15. No overlap (13 < 13 is false; 18 < 15 is false). confirmed. BUSY adds (13,15).
- R-103: 14 to 17. Overlaps (13,15). rejected_conflict.
- R-104: 20 to 23. 23 > 22. rejected_outside_hours.
- R-105: 15 to 19. Inside hours, but 4 > 3. rejected_over_limit.
- R-106: 15 to 18. Hours ok, 3 <= 3. (13,15): 15 < 15 false. (18,20): 18 < 18 false. confirmed. BUSY adds (15,18).
- free = (22 - 10) - 5 - (2 + 3) = 12 - 5 - 5 = 2.

Output:
{"schedule_date":"2026-07-18","facility_name":"Harbor Lanes Bowling Alley","facility_type":"bowling_alley","decisions":[{"request_id":"R-101","decision":"rejected_conflict","end_hour":14},{"request_id":"R-102","decision":"confirmed","end_hour":15},{"request_id":"R-103","decision":"rejected_conflict","end_hour":17},{"request_id":"R-104","decision":"rejected_outside_hours","end_hour":23},{"request_id":"R-105","decision":"rejected_over_limit","end_hour":19},{"request_id":"R-106","decision":"confirmed","end_hour":18}],"free_hours_left":2}

## Last check before answering

1. Same number of decisions as requests, same order.
2. Every end_hour = start + hours.
3. Every decision is one of: confirmed, rejected_outside_hours, rejected_over_limit, rejected_conflict.
4. Only JSON, nothing else.
