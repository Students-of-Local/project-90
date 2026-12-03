---
name: s0297
description: Produce a short user notice about a web application problem, resolution, change, or update.
---

# Web Site User Notice (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"notice_kind": ..., "affected_area": ..., "event_date": ..., "status": ..., "message": ...}

No markdown fences, no extra prose.

## Steps

1. Find the notice kind: problem, resolution, change, or update. Use the rule exactly as listed.
2. Copy the affected area exactly as written, keeping original capitalization.
3. Copy the event date as YYYY-MM-DD.
4. Set status: ongoing (still investigating), resolved (fixed or restored), or scheduled (planned, will be).
5. Set message from the kind: problem -> "Problem reported; investigating.", resolution -> "Problem resolved.", change -> "Change applied.", update -> "Update released."

## Traps

- Do not change capitalization of copied text.
- Do not invent dates.
- Do not add keys.

## Examples

### Example 1
Input: On 2026-03-02 the Harbor Supply Co portal checkout page had an error; it is still ongoing.
Output:
{"notice_kind": "problem", "affected_area": "checkout page", "event_date": "2026-03-02", "status": "ongoing", "message": "Problem reported; investigating."}
