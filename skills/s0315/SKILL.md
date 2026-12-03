---
name: s0315
description: Read an IT project submission packet and decide, per deliverable, submit or hold against the quality standard; answer as one JSON object.
---

# Submit Deliverables Against Quality Standards (Project 90, <= 3B Tier)

The input is a submission packet: project name, recipient, a quality standard,
and per-deliverable test results, open defects, sign-off and documentation status.
You decide which deliverables may be submitted and which must be held.

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"project_name": "...", "recipient": "...", "deliverables": [{"name": "...", "decision": "submit", "reason": "meets_standards"}], "submitted_count": 0, "held_count": 0, "package_status": "submit_all"}

Keys appear in exactly this order. No other keys.

## Steps

1. Copy `project_name` (the text after `Project:`) and `recipient` (the text after
   `Submit to:`) character for character, keeping capitals.
2. From the quality standard, read two limits:
   - MIN = minimum test pass rate in percent (95% means MIN = 95).
   - MAXMAJ = maximum open major defects allowed.
   Critical defects have no allowance: any open critical defect fails.
3. Go through the deliverables in the SAME ORDER as the input. Include every one.
   Copy each `name` exactly. Do not skip, sort or merge.
4. For each deliverable test these rules IN THIS ORDER. The FIRST rule that is true
   gives the reason. Stop there.
   1. critical defects is 1 or more -> `critical_defects_open`
   2. sign-off is `pending` OR `rejected` (anything but approved) -> `signoff_not_approved`
   3. pass rate below MIN -> `pass_rate_below_minimum`
      Pass rate test with whole numbers: compute `passed x 100` and `MIN x run`.
      If `passed x 100` is SMALLER than `MIN x run`, the rate is below MIN.
      If they are equal or `passed x 100` is bigger, it is NOT below (exactly MIN is fine).
   4. major defects is MORE than MAXMAJ -> `major_defects_over_limit`
      (equal to MAXMAJ is fine).
   5. documentation is `incomplete` -> `documentation_incomplete`
   6. none of the above -> `meets_standards`
5. `decision` is `submit` only when reason is `meets_standards`. Every other reason
   gives `hold`.
6. `submitted_count` = number of `submit` decisions. `held_count` = number of `hold`
   decisions. They add up to the number of deliverables.
7. `package_status`:
   - `submit_all` when held_count is 0
   - `hold_all` when submitted_count is 0
   - `submit_partial` otherwise
8. Re-read the output: every deliverable present, order kept, counts right.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- `pending` is NOT approved. Only `approved` passes rule 2.
- A rate exactly equal to MIN passes. Exactly MAXMAJ major defects passes.
- Check rules in order: a deliverable with a critical defect AND a missing sign-off
  gets `critical_defects_open`.
- Minor defects and warnings in the packet are not part of the rules; ignore them.
- Do not change names, add units, or fix spelling. Do not drop deliverables.
- Percent in the standard: use 95 for "95%". Ignore % when multiplying.

## Example

Input:
Project: Harbor Supply Co Portal Upgrade
Submit to: Harbor Supply Co PMO
Quality standard QS-4: test pass rate at least 95%; open major defects at most 2;
open critical defects must be 0.

Deliverable: Data Migration Scripts | tests 192 of 200 passed | critical 0 | major 1 | Sign-off approved | Docs complete
Deliverable: User Guide | tests 40 of 40 passed | critical 0 | major 0 | Sign-off pending | Docs complete
Deliverable: API Gateway Build | tests 135 of 150 passed | critical 0 | major 0 | Sign-off approved | Docs complete
Deliverable: Reporting Module | tests 80 of 80 passed | critical 1 | major 0 | Sign-off approved | Docs complete

Work:
- Data Migration Scripts: 192x100 = 19200; 95x200 = 19000; not smaller. Major 1 <= 2. Docs complete. -> submit.
- User Guide: critical 0; sign-off pending -> signoff_not_approved, hold.
- API Gateway Build: critical 0; approved; 135x100 = 13500 is smaller than 95x150 = 14250 -> pass_rate_below_minimum, hold.
- Reporting Module: critical 1 -> critical_defects_open, hold.
- submitted 1, held 3, so submit_partial.

Output:
{"project_name": "Harbor Supply Co Portal Upgrade", "recipient": "Harbor Supply Co PMO", "deliverables": [{"name": "Data Migration Scripts", "decision": "submit", "reason": "meets_standards"}, {"name": "User Guide", "decision": "hold", "reason": "signoff_not_approved"}, {"name": "API Gateway Build", "decision": "hold", "reason": "pass_rate_below_minimum"}, {"name": "Reporting Module", "decision": "hold", "reason": "critical_defects_open"}], "submitted_count": 1, "held_count": 3, "package_status": "submit_partial"}
