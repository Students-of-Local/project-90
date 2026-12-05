---
name: s1089
description: Check whether the changes made on a customer ticket resolved the problem, using the change log and post-change readings.
---

# Verify Customer Ticket Resolution (Project 90, <= 3B Tier)

## Output Format

Return a single JSON object with exactly these keys and no extra text or fences:

{"ticket_id": "<ticket id>", "resolved": "resolved" or "not_resolved", "post_change_value": <number>, "verification_date": "<YYYY-MM-DD>"}

## Steps

1. Copy the ticket identifier exactly as it appears, with original capitalization.
2. Read the post-change reading (the value the verification check recorded).
3. Read the target value the service agreement promises.
4. The problem is resolved only if the post-change reading equals the target value exactly. Otherwise it is not resolved.
5. Copy the verification date (checked_on) as `YYYY-MM-DD`.
6. Do not decide resolution from the change log alone; a change being applied does not mean the problem is fixed.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- A change marked applied is not proof of resolution; use the post-change reading.
- "Within" here means exactly equal to the target, not merely close to it.
- Copy the ticket id with its original capitalization.
- Remove thousands separators but keep every digit (`1,250` becomes `1250`).

## Examples

### Example 1
Input:
Ticket TKT-40213 for Mara Quillon. Reported billing overcharge 129.5, promised 99.0. Change CHG-771 rebated the overcharge, applied 2026-03-02. Verified: yes, post-change reading 99.0, checked 2026-03-04.
Output:
{"ticket_id": "TKT-40213", "resolved": "resolved", "post_change_value": 99.0, "verification_date": "2026-03-04"}

### Example 2
Input:
Ticket TKT-51007 for Harbor Supply Co. Delivery issue, promised 3 days. Change CHG-802 rescheduled the carrier, applied 2026-04-11. Verified: no, post-change reading 5, checked 2026-04-13.
Output:
{"ticket_id": "TKT-51007", "resolved": "not_resolved", "post_change_value": 5, "verification_date": "2026-04-13"}
