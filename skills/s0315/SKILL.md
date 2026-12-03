---
name: s0315
description: Check each project deliverable against the quality standards (review, open defects, test pass rate) and decide submit or hold, as one JSON object.
---

# Submit Deliverables Against Quality Standards (Project 90, <= 3B Tier)

The input is a submission packet: quality standards plus a register of deliverables.
You check every deliverable and decide `submit` or `hold`.

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words.

{"deliverables": [{"name": "<name>", "review_check": "pass|fail", "defect_check": "pass|fail", "pass_rate_check": "pass|fail", "decision": "submit|hold"}], "submit_count": <int>, "hold_count": <int>, "package": "full_package|partial_package|nothing_to_submit"}

One entry per deliverable, in register order. Keys in exactly this order.

## Steps

1. Find the standards in the packet:
   - P = the minimum test pass rate in percent (example: 95% gives P = 95).
   - D = the maximum number of open defects allowed (example: 2).
   - Reviewer approval is required for every deliverable.
2. List the deliverables in the order the register (or list) first names them.
   If pass rates, defects or review status appear in a different table or
   paragraph, match them to the deliverable by NAME, not by position.
3. Copy each name character for character, same capitals, no extra quotes or ID codes.
   Example: `Harbor Supply Co Billing Portal` stays `Harbor Supply Co Billing Portal`.
4. For each deliverable do the three checks:
   - `review_check`: `pass` ONLY when the review status is exactly the word
     `Approved` or `Signed off` and nothing else. Every other status is `fail`:
     `Pending`, `In review`, `Awaiting review`, `Rejected`, `Returned for rework`,
     `Conditionally approved`, `Approved with conditions`. (A conditional
     approval is NOT an approval here.)
   - `defect_check`: `pass` when open defects <= D. Equal to D passes
     (2 open with D = 2 passes; 3 open fails; D = 0 needs exactly 0).
   - `pass_rate_check`: `pass` when pass rate >= P. Equal to P passes
     (95% with P = 95 passes; 94.9% fails). Compare the digits carefully.
5. `decision`: `submit` when ALL THREE checks are `pass`. If even one is `fail`, `hold`.
6. `submit_count` = how many `submit`. `hold_count` = how many `hold`.
   They add up to the number of deliverables. Numbers have no commas.
7. `package`:
   - `full_package` when hold_count is 0.
   - `nothing_to_submit` when submit_count is 0.
   - `partial_package` otherwise.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not drop, add, merge or reorder deliverables.
- Do not treat "Approved with conditions" or "Conditionally approved" as approved.
- Do not use minor numbers (budget, size, hours): only review status,
  open defects and test pass rate matter.
- Do not hold a deliverable that exactly equals a limit; equal passes.
- Do not change the spelling or capitals of a name.
- Use the pass rate of the deliverable, not the project-wide average, if both are shown.

## Example

Input:
Harbor Supply Co - Release 4 submission packet
QA plan section 3: every deliverable needs reviewer approval, a test pass rate of at least 95%, and no more than 2 open defects.

Register
Deliverable | Review | Pass rate | Open defects
Inventory Sync Module | Approved | 97.5% | 1
Warehouse Dashboard | Conditionally approved | 96% | 0
API Test Report | Signed off | 95% | 3
User Training Guide | Approved | 93.2% | 2

Work: P = 95, D = 2.
- Inventory Sync Module: Approved pass; 1 <= 2 pass; 97.5 >= 95 pass; submit.
- Warehouse Dashboard: Conditionally approved fail; 0 <= 2 pass; 96 >= 95 pass; hold.
- API Test Report: Signed off pass; 3 > 2 fail; 95 >= 95 pass; hold.
- User Training Guide: Approved pass; 2 <= 2 pass; 93.2 < 95 fail; hold.
- 1 submit, 3 hold, so partial_package.

Output:
{"deliverables": [{"name": "Inventory Sync Module", "review_check": "pass", "defect_check": "pass", "pass_rate_check": "pass", "decision": "submit"}, {"name": "Warehouse Dashboard", "review_check": "fail", "defect_check": "pass", "pass_rate_check": "pass", "decision": "hold"}, {"name": "API Test Report", "review_check": "pass", "defect_check": "fail", "pass_rate_check": "pass", "decision": "hold"}, {"name": "User Training Guide", "review_check": "pass", "defect_check": "pass", "pass_rate_check": "fail", "decision": "hold"}], "submit_count": 1, "hold_count": 3, "package": "partial_package"}

If the checker prints FIX: lines, change exactly what they say and answer again.
