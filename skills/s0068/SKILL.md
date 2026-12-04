---
name: s0068
description: Review a loss prevention exception report (voids, refunds, price overrides, cash over/short) against the policy limits and output one JSON verdict per row.
---

# Loss Prevention Exception Review (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words.

{"store": "Harbor Supply Co", "report_id": "LPX-20418",
 "entries": [
  {"ref": "R2-0101", "decision": "compliant"},
  {"ref": "R2-0102", "decision": "investigate"}
 ],
 "flagged_count": 1, "overall": "exceptions_found"}

Keys: store, report_id, entries, flagged_count, overall. Nothing else.

## The four decisions (exact rules)

- compliant = the row follows the guidelines. No action.
- document_variance = a cash row that is above the tolerance but not above the investigate limit.
- investigate = a cash row above the investigate limit.
- missing_approval = a void, refund or price override above the approval limit that was NOT approved by a manager.

"At or below a limit" is fine. "Above" means strictly greater. An amount equal to a limit is NOT above it.

## Steps

1. store: copy the store name exactly as written in the header, same capitalization, keep Co / Inc / Pharmacy words. Leave out the store number.
2. report_id: copy the report number exactly, with its prefix and dash (LPX-20418).
3. Find the three limits in the policy text. Write them as plain numbers (no $, no commas: 1,250.00 is 1250):
   - TOL = cash over/short tolerance (small amount that needs no action)
   - INV = cash variance above which it must be investigated
   - APP = amount above which voids, refunds and price overrides need manager approval
4. Go through the exception rows from top to bottom. Make one entry per row, same order. Never skip, merge or add a row. Heading lines, column titles and total lines are not rows.
5. For each row read: ref, kind, amount, approval.
   - ref: copy exactly (R2-0101). Drop list numbers like 1) and bullets.
   - amount: the number only. Drop $, commas, a minus sign, parentheses and the words short/over. (4.75), -4.75, short 4.75 and $4.75 all mean 4.75.
   - kind is a CASH row if the row says cash over/short, drawer variance, till variance, cash short or cash over. Otherwise it is a void, refund or price override (manual price change).
   - approval: manager approved / Mgr override / approved by manager = manager. self-approved / cashier override = NOT a manager. no approval / unapproved / none = NOT a manager. n/a = NOT a manager.
6. Decide each row. Use the first rule that fits:
   - CASH row: amount <= TOL -> compliant. amount <= INV -> document_variance. Otherwise -> investigate. Ignore the approval column on cash rows.
   - Other row: amount <= APP -> compliant. Else approval is manager -> compliant. Else -> missing_approval.
7. flagged_count = how many entries are NOT compliant (count them, it is a whole number).
8. overall = "all_compliant" if flagged_count is 0, else "exceptions_found".
9. Re-read: entries count equals the number of rows, order unchanged, only the four decision words used.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not use the approval column for cash rows.
- Self-approved or cashier override is not manager approval.
- Equal to the limit is not above the limit (50.00 with APP 50 is compliant).
- Do not mix the limits: cash rows use TOL and INV only; other rows use APP only.
- Do not print amounts, names of cashiers, or any extra key.
- A big amount with manager approval is compliant.
- Do not change the case of the store name or the report number.

## Example 1 (table layout)

Input:
Store: Harbor Supply Co (Store 14)
Loss Prevention Exception Report LPX-20418, week ending 2025-03-09
Policy: cash over/short up to $5.00 is within tolerance. Cash variances above $25.00 must be investigated. Voids, refunds and price overrides above $50.00 need manager approval.

Ref | Type | Amount | Approval
R2-0101 | Drawer variance | (4.75) | n/a
R2-0102 | Void | $50.00 | none
R2-0103 | Refund | $1,120.00 | Mgr override
R2-0104 | Price override | $62.40 | self-approved
R2-0105 | Till variance | 25.00 over | n/a
R2-0106 | Cash over/short | -38.20 | n/a

Thinking: TOL 5, INV 25, APP 50.
R2-0101 cash 4.75 <= 5 compliant. R2-0102 void 50 <= 50 compliant. R2-0103 1120 > 50 but manager: compliant. R2-0104 62.40 > 50, self: missing_approval. R2-0105 cash 25 > 5, <= 25: document_variance. R2-0106 cash 38.20 > 25: investigate. Flagged 3.

Output:
{"store": "Harbor Supply Co", "report_id": "LPX-20418",
 "entries": [
  {"ref": "R2-0101", "decision": "compliant"},
  {"ref": "R2-0102", "decision": "compliant"},
  {"ref": "R2-0103", "decision": "compliant"},
  {"ref": "R2-0104", "decision": "missing_approval"},
  {"ref": "R2-0105", "decision": "document_variance"},
  {"ref": "R2-0106", "decision": "investigate"}
 ],
 "flagged_count": 3, "overall": "exceptions_found"}

## Example 2 (list layout)

Input:
Store: Lakeview Pharmacy
Report no. LPX-7731
Limits: cash tolerance 2.00; investigate above 10.00; manager approval needed above 100.00
1) V-88 voided transaction 100.01 - approved by manager
2) V-89 refund 99.99 - no approval
3) D-12 drawer variance short 2.00 - n/a
4) D-13 till variance over 10.01 - supervisor n/a

Thinking: TOL 2, INV 10, APP 100. V-88 manager: compliant. V-89 99.99 <= 100: compliant. D-12 2.00 <= 2: compliant. D-13 10.01 > 10: investigate. Flagged 1.

Output:
{"store": "Lakeview Pharmacy", "report_id": "LPX-7731",
 "entries": [
  {"ref": "V-88", "decision": "compliant"},
  {"ref": "V-89", "decision": "compliant"},
  {"ref": "D-12", "decision": "compliant"},
  {"ref": "D-13", "decision": "investigate"}
 ],
 "flagged_count": 1, "overall": "exceptions_found"}
