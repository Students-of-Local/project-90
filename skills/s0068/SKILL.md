---
name: s0068
description: Review a loss prevention packet (POS exception report plus cash over/short log) against the written guidelines and output a strict JSON adherence review.
---

# Loss Prevention Exception and Cash Review (Project 90, <= 3B Tier)

The input is a store packet with three parts:
1. Guidelines: cash tolerance, escalation amount, approval threshold, and per-type count limits.
2. POS exception report: one row per associate with type, count, total amount, approval.
3. Cash count log: one row per register with expected cash and counted cash.

You output ONE JSON object. No markdown fences. No extra words before or after.

## Output Format

{"overall":"...","exception_reviews":[{"associate":"...","decision":"..."}],"drawer_reviews":[{"register":"...","variance":0,"status":"..."}],"flagged_exceptions":0,"flagged_drawers":0}

- exception_reviews: one entry per exception row, SAME ORDER as the report.
- drawer_reviews: one entry per register row, SAME ORDER as the log.
- associate and register: copy character for character from the input (same capital letters, same spaces).
- Numbers: no $ sign, no thousands commas. `1,204.50` becomes `1204.50`. Keep every digit.

## Steps

1. Write down the 3 dollar numbers and the 4 count limits from the guidelines.
2. For EACH exception row decide `decision` using the type's count limit:
   - count_bad = the row's count is MORE than the limit for its type. Equal to the limit is fine.
   - approval_bad = the row's total amount is MORE than the approval threshold AND the row says `No manager approval`. Equal to the threshold is fine. If the row says `Approved by manager`, approval_bad is false.
   - count_bad and approval_bad both true: `both`
   - only count_bad: `over_count`
   - only approval_bad: `missing_approval`
   - neither: `compliant`
3. For EACH register compute `variance` = counted cash MINUS expected cash. Short drawer gives a negative number. Over drawer gives a positive number. Round to 2 decimals.
4. Set `status` from the size of the variance, ignoring the minus sign (call it size):
   - size is cash tolerance or LESS: `within_tolerance` (equal counts as within; a size of exactly the tolerance is still within_tolerance)
   - size is more than tolerance but equal to or less than escalation amount: `investigate`
   - size is MORE than escalation amount: `escalate`
5. flagged_exceptions = how many exception entries are not `compliant`.
   flagged_drawers = how many drawer entries are not `within_tolerance`.
6. overall = `adherent` if flagged_exceptions is 0 AND flagged_drawers is 0. Otherwise `follow_up_needed`.
7. Re-read: entry counts match the input rows, order is the same, counts in step 5 match your entries.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not compute expected minus counted. It is counted minus expected.
- Do not flag a count that equals the limit, or an amount that equals the threshold.
- Do not use the approval threshold for drawers or the cash tolerance for exceptions.
- Do not drop, reorder, or merge rows, even when the same associate appears twice.
- Do not add fields such as notes or reasons.
- Use the limit for the row's OWN type (Void uses the void limit, Refund the refund limit, Discount Override the discount_override limit, No Sale the no_sale limit).

## Example

Input:
HARBOR STREET STORE - LOSS PREVENTION REVIEW PACKET
Guidelines: drawer over/short tolerance $5.00; escalate to LP manager above $20.00; manager approval required when a row total is above $100.00. Per-shift limits: Void 4, Refund 3, Discount Override 2, No Sale 5.
POS Exception Report
Associate | Type | Count | Total | Mgr sign-off
Dana Whitfield | Void | 6 | $85.00 | Approved by manager
Omar Reyes | Refund | 2 | $140.00 | No manager approval
Lena Park | Discount Override | 3 | $220.00 | No manager approval
Ivan Cole | No Sale | 5 | $0.00 | No manager approval
Cash Count Log
Register | Expected | Counted
Register 1 | $1,204.50 | $1,204.50
Register 2 | $980.00 | $972.25
Register 3 | $1,310.40 | $1,346.15
Register 4 | $500.00 | $495.00

Work:
- Dana: Void limit 4, count 6 is more, so count_bad. 85.00 is not above 100.00, so approval fine. Result over_count.
- Omar: Refund limit 3, count 2 fine. 140.00 is above 100.00 and no approval, so missing_approval.
- Lena: Discount Override limit 2, count 3 is more. 220.00 above 100.00 and no approval. Result both.
- Ivan: No Sale limit 5, count 5 is equal, fine. 0.00 is not above 100.00. Result compliant.
- Register 1: 1204.50 - 1204.50 = 0.00, within_tolerance.
- Register 2: 972.25 - 980.00 = -7.75, size 7.75 is above 5.00 and not above 20.00: investigate.
- Register 3: 1346.15 - 1310.40 = 35.75, above 20.00: escalate.
- Register 4: 495.00 - 500.00 = -5.00, size 5.00 equals tolerance: within_tolerance.
- flagged_exceptions 3, flagged_drawers 2, overall follow_up_needed.

Output:
{"overall":"follow_up_needed","exception_reviews":[{"associate":"Dana Whitfield","decision":"over_count"},{"associate":"Omar Reyes","decision":"missing_approval"},{"associate":"Lena Park","decision":"both"},{"associate":"Ivan Cole","decision":"compliant"}],"drawer_reviews":[{"register":"Register 1","variance":0.0,"status":"within_tolerance"},{"register":"Register 2","variance":-7.75,"status":"investigate"},{"register":"Register 3","variance":35.75,"status":"escalate"},{"register":"Register 4","variance":-5.0,"status":"within_tolerance"}],"flagged_exceptions":3,"flagged_drawers":2}
