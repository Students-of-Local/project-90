---
name: s1089
description: Verify that recorded corrective changes resolved a customer service problem and report the result as one JSON object.
---

# Verify Customer Problem Resolution (Project 90, <= 3B Tier)

## Output Format

Reply with exactly one JSON object, no markdown fences, no prose:

{"case_id": "<case id>", "customer_name": "<name>", "problem_category": "<category>", "change_verified": "<yes|no|partial>", "changes_applied": <integer>, "changes_required": <integer>, "days_to_resolve": <integer>, "follow_up_date": "<YYYY-MM-DD>"}

## Steps

1. Copy `case_id` and `customer_name` exactly as written, keeping original capitalization.
2. Choose `problem_category` from the cues in the input (billing, delivery, product_defect, account_access, other).
3. Set `changes_required` to the number of corrective actions the problem needs.
4. Set `changes_applied` to the number of those actions recorded as completed.
5. Set `change_verified`:
   - "yes" only when `changes_applied` equals `changes_required` and it is at least 1.
   - "partial" when `changes_applied` is above 0 but below `changes_required`.
   - "no" when `changes_applied` is 0.
   This is the exact rule. "yes" means equal, not merely "most".
6. Set `days_to_resolve` to the stated days from opening to resolution. Keep the integer only.
7. Set `follow_up_date` = opened date + (days_to_resolve + follow-up offset days). Write it as YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the case of names or ids ("Dana Reyes" stays "Dana Reyes").
- Remove thousands separators but keep every digit: 1,250 becomes 1250.
- "yes" is exact equality only. Two of three actions is "partial", not "yes".
- Do not invent actions that the input does not list.

## Examples

### Example 1
Input: Case CS-20417 opened 2026-03-02 for Dana Reyes. Problem: an invoice charge was wrong. Required 2 corrections; both recorded as done. Resolved in 3 days. Follow-up scheduled 14 days after resolution.
Output:
{"case_id": "CS-20417", "customer_name": "Dana Reyes", "problem_category": "billing", "change_verified": "yes", "changes_applied": 2, "changes_required": 2, "days_to_resolve": 3, "follow_up_date": "2026-03-19"}

### Example 2
Input: Case CS-31108 opened 2026-01-10 for Marcus Obi. Problem: a delivery was late. Required 3 actions; 1 recorded as done. Resolved in 7 days. Follow-up 5 days after resolution.
Output:
{"case_id": "CS-31108", "customer_name": "Marcus Obi", "problem_category": "delivery", "change_verified": "partial", "changes_applied": 1, "changes_required": 3, "days_to_resolve": 7, "follow_up_date": "2026-01-22"}
