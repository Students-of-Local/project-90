---
name: s0943
description: Assign group requests to courts, lanes, diamonds or golf courses from a booking sheet and return a JSON schedule.
---

# Recreation Facility Scheduling (Project 90, <= 3B Tier)

You get one facility's booking sheet: kind of facility, number of units, opening and closing hours, existing reservations, and a list of new requests. You decide each request in order and answer with JSON only.

## Output Format

One JSON object. No ``` fences, no other text.

{"schedule": [{"group": "<name>", "decision": "<value>", "unit": 0, "start_hour": 0}], "booked_count": 0}

- One entry in `schedule` per request, in the same order as the requests.
- `group`: copy the name character for character, same capitalization (example: `Harbor Supply Co`).
- `decision` is exactly one of:
  - `booked`: a unit was assigned.
  - `too_long`: the request asks for more hours than the facility maximum.
  - `outside_hours`: it starts before opening, or ends after closing.
  - `full`: it is allowed, but no unit is free for all of its hours.
- `unit`: the unit number when booked (Court 3 -> 3). Otherwise 0.
- `start_hour`: the requested start hour (24-hour number) when booked. Otherwise 0.
- `booked_count`: how many entries are `booked`.

## Maximum hours per request

- Tennis Courts: 2 hours
- Bowling Alley (lanes): 2 hours
- Softball Diamonds: 3 hours
- Golf Course (courses): 5 hours

A request EQUAL to the maximum is fine. Only MORE than the maximum is `too_long`.

## Steps

1. Find the facility kind and write down its maximum hours (table above).
2. Convert every time to a 24-hour whole number: 8 AM = 8, 12 noon = 12, 2 PM = 14, 9:00 PM = 21, 14:00 = 14.
3. Write the opening hour, the closing hour and the unit count.
4. Make a busy list from the existing reservations. A reservation from 9 to 11 on unit 1 holds hours 9 and 10 only. Hour 11 is free. So the end hour is NOT held.
5. Go through the requests one at a time, in the order listed. For each request with start S and length N, the hours it needs are S, S+1, ... S+N-1 (end = S+N).
   - a. If N is more than the maximum: `too_long`. Stop.
   - b. Else if S is less than the opening hour, or S+N is more than the closing hour: `outside_hours`. Stop. (Ending exactly at closing is allowed.)
   - c. Else check unit 1, then unit 2, then unit 3, and so on. Take the FIRST unit that is free for every needed hour. Decision `booked`, add those hours to that unit's busy list.
   - d. If no unit is free: `full`.
6. Only `booked` requests add to the busy list. Refused requests change nothing.
7. Count the `booked` entries for `booked_count`.
8. Reread: the entries are in request order, every group name is copied exactly, refused entries have unit 0 and start_hour 0.

## Traps (Do Not Do These)

- Do not hold the end hour: a booking 9 to 11 does not block a request that starts at 11.
- Do not skip lower unit numbers: always try unit 1 first.
- Do not forget earlier new bookings: a request booked earlier blocks later requests.
- Do not move a request to another hour. Never invent a new start time.
- Check too_long BEFORE outside_hours, and both before `full`.
- Do not change group names (no trimming letters, no lowercase).
- Numbers are plain JSON numbers, not text: `3`, not `"3"`.

## Example

Input:
Tennis Courts, 3 courts. Open 8 AM to 8 PM.
Already booked: Court 1 9:00-11:00; Court 2 8:00-10:00.
New requests in order received:
1. Harbor Supply Co, 9 AM, 2 hours
2. Eastside Juniors, 9 AM, 3 hours
3. Night Owls Club, 7 PM, 2 hours
4. Pine Street Team, 9 AM, 1 hour
5. Ana Reyes, 10 AM, 1 hour

Work: tennis maximum is 2. Open 8, close 20. Busy: unit 1 hours 9,10; unit 2 hours 8,9.
1. Harbor Supply Co needs 9,10. Unit 1 busy, unit 2 busy at 9, unit 3 free -> booked unit 3. Unit 3 busy 9,10.
2. Eastside Juniors: 3 is more than 2 -> too_long.
3. Night Owls Club: 19+2 = 21 is more than 20 -> outside_hours.
4. Pine Street Team needs 9. Units 1, 2, 3 all busy at 9 -> full.
5. Ana Reyes needs 10. Unit 1 busy at 10. Unit 2 is free at 10 (its booking ended at 10) -> booked unit 2.
booked_count = 2.

Output:
{"schedule": [{"group": "Harbor Supply Co", "decision": "booked", "unit": 3, "start_hour": 9}, {"group": "Eastside Juniors", "decision": "too_long", "unit": 0, "start_hour": 0}, {"group": "Night Owls Club", "decision": "outside_hours", "unit": 0, "start_hour": 0}, {"group": "Pine Street Team", "decision": "full", "unit": 0, "start_hour": 0}, {"group": "Ana Reyes", "decision": "booked", "unit": 2, "start_hour": 10}], "booked_count": 2}

## Second example (shows ending exactly at closing)

Input: Softball Diamonds, 2 diamonds, open 9 to 21. Diamond 1 booked 9-12. Request: Dana Ortiz, 6 PM, 3 hours.
Work: maximum 3, ok. 18+3 = 21 is not more than 21, ok. Diamond 1 free at 18,19,20 -> booked unit 1.
Output:
{"schedule": [{"group": "Dana Ortiz", "decision": "booked", "unit": 1, "start_hour": 18}], "booked_count": 1}
