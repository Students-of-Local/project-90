---
name: s0068
description: Review a store's loss prevention exception report and drawer cash counts against guideline limits and output a JSON adherence review.
---

# Loss Prevention Exception and Cash Review (Project 90, <= 3B Tier)

The input is a report with a guideline excerpt, an exception list and a drawer cash log.
You output ONE JSON object. No ``` fences. No extra words.

## Output Format

{"store_name": "<copy exactly>",
 "exception_reviews": [{"txn_id": "<copy>", "decision": "<value>"}],
 "cash_reviews": [{"drawer_id": "<copy>", "variance": <number>, "decision": "<value>"}],
 "net_variance": <number>,
 "exception_violation_count": <integer>,
 "cash_flag_count": <integer>,
 "overall": "<value>"}

Keep every exception row and every drawer row, in the same order as the input.
Copy store name, txn ids and drawer ids character for character (capitals, dashes, spaces).
Write money as plain numbers: `$1,131.25` becomes `1131.25`; `1,200.00` becomes `1200`. Keep every digit.

## Steps

1. Copy the store name.
2. Find the guideline limits: one dollar limit per type (void, refund, discount, price override), the cash tolerance and the escalation amount.
3. For each exception row, look up the limit for ITS type. Then pick the decision:
   - `adherent`: amount is less than or equal to the limit (equal counts as adherent, even with no approval), OR amount is over the limit and approval is by a manager.
   - `missing_approval`: amount is strictly over the limit and the row says NO APPROVAL.
   - `self_approved`: amount is strictly over the limit and the cashier approved it himself or herself (self-approved).
   - Approval does not matter when the amount is not over the limit: that row is `adherent`.
4. For each drawer: variance = counted cash minus expected cash (negative means short). Keep 2 decimals at most.
   Let size = the variance without its minus sign. Pick the decision, checking in this order:
   - `within_tolerance`: size is less than or equal to the cash tolerance (this includes equal).
   - `overage_document`: otherwise, and the variance is positive (drawer is over).
   - `shortage_escalate`: otherwise, the drawer is short and size is greater than or equal to the escalation amount (equal escalates).
   - `shortage_document`: otherwise (short, bigger than tolerance, smaller than escalation amount).
   Note: `overage_document` and `shortage_document` are NOT escalations; only `shortage_escalate` is.
5. `net_variance` = sum of all drawer variances (keep the signs).
6. `exception_violation_count` = number of exception rows whose decision is not `adherent`.
7. `cash_flag_count` = number of drawers whose decision is not `within_tolerance`.
8. `overall`, first rule that fits:
   - `escalate` if any drawer is `shortage_escalate`.
   - `follow_up` if exception_violation_count > 0 or cash_flag_count > 0.
   - `all_clear` otherwise.
9. Re-read the output: same number of rows as the input, decisions spelled exactly as above.

## Traps (Do Not Do These)

- Do not use one limit for all types; use the limit of the row's own type.
- Amount equal to the limit is NOT over the limit.
- Variance is counted minus expected, never expected minus counted.
- A manager-approved row over the limit is `adherent`.
- Do not drop, add or reorder rows. Do not add fields.
- Do not write `$`, commas or quotes around numbers.

## Example

Input:
HARBOR SUPPLY CO - Loss Prevention Exception Report
Store: Harbor Supply Co
Guideline LP-4: manager approval is required when an exception is over these limits: VOID $50.00, REFUND $75.00, DISCOUNT $40.00, PRICE OVERRIDE $25.00. Drawer variance up to $5.00 either way is tolerated. A shortage of $50.00 or more goes to investigation.
Exceptions:
T-1001 | VOID | $62.50 | NO APPROVAL
T-1002 | REFUND | $75.00 | NO APPROVAL
T-1003 | DISCOUNT | $120.00 | approved by manager
T-1004 | PRICE OVERRIDE | $30.00 | cashier self-approved
Drawer counts (expected / counted):
D-01 | 850.00 | 847.50
D-02 | 1,200.00 | 1,131.25
D-03 | 400.00 | 409.00
D-04 | 600.00 | 590.00

Work: T-1001 void 62.50 > 50 and no approval -> missing_approval. T-1002 refund 75.00 equals limit -> adherent. T-1003 over limit but manager -> adherent. T-1004 30 > 25 self -> self_approved.
D-01 -2.50 within. D-02 -68.75, size 68.75 >= 50 -> shortage_escalate. D-03 +9.00 -> overage_document. D-04 -10.00, size 10 > 5 and < 50 -> shortage_document.
Net = -2.5 - 68.75 + 9 - 10 = -72.25. Violations 2. Cash flags 3. Escalation present.

Output:
{"store_name": "Harbor Supply Co", "exception_reviews": [{"txn_id": "T-1001", "decision": "missing_approval"}, {"txn_id": "T-1002", "decision": "adherent"}, {"txn_id": "T-1003", "decision": "adherent"}, {"txn_id": "T-1004", "decision": "self_approved"}], "cash_reviews": [{"drawer_id": "D-01", "variance": -2.5, "decision": "within_tolerance"}, {"drawer_id": "D-02", "variance": -68.75, "decision": "shortage_escalate"}, {"drawer_id": "D-03", "variance": 9.0, "decision": "overage_document"}, {"drawer_id": "D-04", "variance": -10.0, "decision": "shortage_document"}], "net_variance": -72.25, "exception_violation_count": 2, "cash_flag_count": 3, "overall": "escalate"}
