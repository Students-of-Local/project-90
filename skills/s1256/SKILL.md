---
name: s1256
description: Summarize a correspondence follow-up log into open count, overdue count, and per-item overdue flag and next action date.
---

# Correspondence Tracking Follow-Up Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences.

{"open_count": <integer>, "overdue_count": <integer>, "items": [{"ref": "<ref>", "overdue": "yes" or "no", "next_action_date": "YYYY-MM-DD"}]}

## Steps

1. Read the reporting date (as of).
2. For each correspondence item, in log order, keep its reference code exactly as written, including capitals and hyphens.
3. An item is open when its status is open, pending, or awaiting reply. Closed items are not open.
4. An item is overdue only when it is open AND its due date is earlier than the reporting date. A due date equal to the reporting date is NOT overdue.
5. open_count is the number of open items. overdue_count is the number of overdue items.
6. Copy next_action_date exactly as written in YYYY-MM-DD form.
7. Output one entry per input item, in input order.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not treat a due date equal to the reporting date as overdue.
- Do not count closed items as open.
- Do not change the case or spelling of reference codes.

## Examples

### Example 1
Input:
As of: 2026-03-10
Items:
- CL-2041 | open | due 2026-03-05 | next action 2026-03-12
- CL-2042 | closed | due 2026-02-20 | next action 2026-02-20
Output:
{"open_count": 1, "overdue_count": 1, "items": [{"ref": "CL-2041", "overdue": "yes", "next_action_date": "2026-03-12"}, {"ref": "CL-2042", "overdue": "no", "next_action_date": "2026-02-20"}]}

### Example 2
Input:
As of: 2026-04-01
Items:
- AB-7 | pending | due 2026-04-01 | next action 2026-04-03
Output:
{"open_count": 1, "overdue_count": 0, "items": [{"ref": "AB-7", "overdue": "no", "next_action_date": "2026-04-03"}]}
