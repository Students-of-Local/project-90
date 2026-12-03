---
name: s1175
description: Check whether seats or cabins are open on each customer's requested date and class, and assign the first open ones, producing one JSON object.
---

# Space Availability and Assignment (Project 90, <= 3B Tier)

Input: an availability chart (rows: space id, travel date, class, status) and a queue of customer requests (name, date, class, number of travelers). Output: ONE JSON object. No ``` fences, no other text.

## Output Format

{"requests":[{"customer":"<name>","open_matching":<int>,"decision":"assigned","spaces_assigned":<int>}],
 "spaces":[{"space_id":"<id>","assigned_request":<int>}]}

- `requests`: one item per request, in queue order.
- `spaces`: one item per chart row, in chart order (every row, even booked ones, even if the same id appears on several dates).
- `customer` and `space_id`: copy character for character, same capitalization (`Harbor Supply Co`).
- `decision` is only `assigned` or `not_available`.

## Steps

1. Read the chart rows in order. A row is USABLE only if its status is open (the word `open` or `available`). Statuses `booked`, `sold`, `blocked`, `out of service` are NOT usable.
2. Class words: `standard` or `coach` = standard. `premium` or `first class` = premium.
3. Handle the requests one at a time, in queue order (request 1, then 2, ...). Earlier requests take spaces first.
4. For one request, find the MATCHING rows: usable, same travel date, same class, and not already given to an earlier request. `open_matching` = how many such rows.
5. If `open_matching` is at least the number of travelers: decision `assigned`. Take the FIRST matching rows in chart order, exactly as many as travelers. Set their `assigned_request` to this request's number (1, 2, 3 ...). `spaces_assigned` = number of travelers.
6. If `open_matching` is smaller than the number of travelers: decision `not_available`, `spaces_assigned` 0. Take NO spaces (no partial seating). This also holds when the date is not in the chart at all (`open_matching` 0).
7. Every chart row not taken gets `assigned_request` 0.
8. Check: for each request N, the number of rows with `assigned_request` N equals its `spaces_assigned`.

## Traps (Do Not Do These)

- Do not assign a space on a different date or in a different class, even if it is the only one open.
- Do not give a request only some of the travelers it needs.
- Do not give one space to two requests. A space taken by request 1 is gone for request 2.
- Do not skip booked or blocked rows in the `spaces` list; list them with 0.
- Do not reorder rows or requests. Do not add fields or comments.
- `assigned_request` is the request's number in the queue (1, 2, 3), not the party size.

## Example

Input:
EASTBOUND COACH 22 - seat chart
Seat | Date | Class | Status
C1-1A | 2026-06-02 | standard | open
C1-1B | 2026-06-02 | standard | open
C1-2A | 2026-06-02 | standard | booked
C1-3A | 2026-06-02 | premium | open
C1-1A | 2026-06-03 | standard | open
Requests:
1. Harbor Supply Co - 2026-06-02 - standard - 2 travelers
2. Dana Okoye - 2026-06-02 - standard - 1 traveler
3. Lee Park - 2026-06-02 - premium - 1 traveler

Work: Request 1 matches C1-1A and C1-1B (2 open), needs 2, so assigned. Request 2: the only other standard seat on 06-02 is booked, so 0 open, not_available. Request 3: C1-3A is open, assigned. C1-1A on 06-03 is a different date, so it stays 0.

Output:
{"requests":[{"customer":"Harbor Supply Co","open_matching":2,"decision":"assigned","spaces_assigned":2},{"customer":"Dana Okoye","open_matching":0,"decision":"not_available","spaces_assigned":0},{"customer":"Lee Park","open_matching":1,"decision":"assigned","spaces_assigned":1}],"spaces":[{"space_id":"C1-1A","assigned_request":1},{"space_id":"C1-1B","assigned_request":1},{"space_id":"C1-2A","assigned_request":0},{"space_id":"C1-3A","assigned_request":3},{"space_id":"C1-1A","assigned_request":0}]}
