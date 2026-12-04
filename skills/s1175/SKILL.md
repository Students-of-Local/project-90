---
name: s1175
description: Check whether space is open on each customer's requested travel date and cabin, assign space numbers when it is, and return a JSON list of results.
---

# Check Space on Travel Dates and Assign It (Project 90, <= 3B Tier)

You get an inventory chart (one row per travel date + cabin) and a list of customer requests.
For each request, in the order listed, decide if space is available. If it is, assign space numbers.

## Output Format

Reply with ONE JSON object. No ``` fences. No words before or after it.

{"results":[{"customer":"Harbor Supply Co","decision":"assigned","first_space":38,"last_space":39,"open_after":1}]}

- One result per request, SAME ORDER as the request list. Never skip or add one.
- `customer`: copy the name character for character, same capitalization (`Harbor Supply Co`).
- `decision`: exactly one of `assigned`, `insufficient_space`, `not_operating`.
- `first_space`, `last_space`, `open_after`: whole numbers (no quotes).

## How to read the chart

The chart may be a table with pipes, tabs, or lines of prose. Column names vary:
- capacity = total spaces (Cap, Capacity, Seats, Total, Inventory)
- booked = spaces already taken (Booked, Sold, Held, Reserved)
- status = `OPEN` or `STOP SALE`
- cabin: `Coach` and `Economy` are the same cabin. `Business` and `First` are their own cabins.
- Dates: match the date text exactly (2026-05-02 is not 2026-05-03).
- Party size: "3 seats", "party of 3", "3 pax", "x3" all mean 3.

## Steps

1. For every chart row write down: date, cabin, capacity, booked, status. These are your running numbers.
2. Take request 1. Find the row with the SAME date AND SAME cabin.
3. Apply the first rule that fits:
   - No such row, OR status is `STOP SALE`: decision `not_operating`, first_space 0, last_space 0, open_after 0.
   - Otherwise open = capacity - booked (running booked). If party size is MORE than open: decision `insufficient_space`, first_space 0, last_space 0, open_after = open (unchanged).
   - Otherwise (party size <= open): decision `assigned`.
     first_space = booked + 1
     last_space = booked + party size
     Then booked = booked + party size (update it!). open_after = capacity - new booked.
4. Go to the next request. Use the UPDATED booked number for that date + cabin. Earlier assigned requests use up space. Requests that were not assigned change nothing.
5. Do not reorder requests. Each request is judged on its own, even after an earlier one failed.
6. Before answering: results count equals request count; every assigned result has last_space - first_space + 1 equal to the party size.

## Traps (Do Not Do These)

- Do not use the original booked number for a later request on the same date + cabin. Use the running one.
- `insufficient_space` means the row is OPEN but too few spaces remain. Having 0 left is still `insufficient_space`, not `not_operating`.
- `not_operating` means no row for that date + cabin, or the row is `STOP SALE`. A stop-sale row is `not_operating` even if spaces remain.
- Do not split a party. If 3 are requested and 2 are open, nothing is assigned.
- Do not match a different cabin or a nearby date.
- Do not add fields, comments, or markdown.

## Example

Input:
Coastal Express 214 - inventory
DATE | CABIN | CAPACITY | BOOKED | STATUS
2026-05-02 | Economy | 40 | 37 | OPEN
2026-05-02 | Business | 12 | 12 | OPEN
2026-05-03 | Economy | 40 | 10 | STOP SALE

Requests:
1. Harbor Supply Co - 2026-05-02 - Economy - 2 seats
2. Dana Pike - 2026-05-02 - Economy - 2 seats
3. Ivo Reyes - 2026-05-02 - Business - 1 seat
4. Lena Ortiz - 2026-05-03 - Economy - 1 seat
5. Omar Vale - 2026-05-04 - Economy - 1 seat
6. Pat Lowe - 2026-05-02 - Economy - 1 seat

Work:
1. Economy 05-02: open = 40-37 = 3. Party 2 fits. first 38, last 39. booked is now 39. open_after 1.
2. open = 40-39 = 1. Party 2 is more. insufficient_space, open_after 1.
3. Business: open = 12-12 = 0. Party 1 is more. insufficient_space, open_after 0.
4. STOP SALE: not_operating.
5. No 2026-05-04 row: not_operating.
6. open = 1. Party 1 fits. first 40, last 40. booked is now 40. open_after 0.

Output:
{"results":[{"customer":"Harbor Supply Co","decision":"assigned","first_space":38,"last_space":39,"open_after":1},{"customer":"Dana Pike","decision":"insufficient_space","first_space":0,"last_space":0,"open_after":1},{"customer":"Ivo Reyes","decision":"insufficient_space","first_space":0,"last_space":0,"open_after":0},{"customer":"Lena Ortiz","decision":"not_operating","first_space":0,"last_space":0,"open_after":0},{"customer":"Omar Vale","decision":"not_operating","first_space":0,"last_space":0,"open_after":0},{"customer":"Pat Lowe","decision":"assigned","first_space":40,"last_space":40,"open_after":0}]}
