---
name: s0068
description: Review a register cash report and loss prevention exception report; output one JSON object with the cash discrepancy, compliance results and required action.
---

# Cash Discrepancy and Exception Review (Project 90, <= 3B Tier)

## Output Format

Output ONE raw JSON object. No ``` fences, no explanation. Exactly these 8 keys, in this order:

{"store": "...", "register": "...", "exception_type": "...", "discrepancy": 0.00, "cash_status": "...", "cash_result": "...", "exceptions_result": "...", "action": "..."}

## Steps

1. `store`: copy the store name exactly as written. `register`: copy the register id exactly.
2. `exception_type`: pick by the wording in the report:
   - "voided transactions" / "voids" -> `void`
   - "refunds without receipt" / "refunds" -> `refund`
   - "no-sale drawer opens" / "no-sale" -> `no_sale`
   - "manual discount overrides" / "discount overrides" -> `discount_override`
3. `discrepancy` = counted cash MINUS expected cash. Write a JSON number with two decimals, no `$`, no commas. Counted lower than expected gives a NEGATIVE number.
4. `cash_status`: discrepancy above 0 -> `over`; below 0 -> `short`; exactly 0 -> `balanced`.
5. `cash_result`: ignore the minus sign (absolute value). If it is less than or equal to the tolerance -> `within_tolerance`; if bigger -> `exceeds_tolerance`.
6. `exceptions_result`: exception count less than or equal to the limit -> `within_limit`; count bigger than the limit -> `over_limit`.
7. `action`: count the failed checks (`exceeds_tolerance` and `over_limit` each count as one):
   - 0 failed -> `no_action`
   - 1 failed -> `investigate`
   - 2 failed -> `escalate`
8. Re-read your JSON: 8 keys, enum words spelled exactly, numbers are not in quotes.

## Traps (Do Not Do These)

- Do not compute expected minus counted. It is always counted minus expected.
- Do not put a minus sign in the comparison with tolerance: -11.50 against tolerance 10.00 is 11.50 > 10.00, so it exceeds.
- A discrepancy equal to the tolerance is within it. A count equal to the limit is within it.
- Do not put quotes around the discrepancy number.
- Do not add extra keys, notes or markdown.

## Examples

### Example 1
Input:
Store: Harbor Point. Register: R-4. Expected cash 1,250.00; counted cash 1,238.50. Cash tolerance is $10.00. Exception report: 7 voided transactions, limit 5.

Work: 1238.50 - 1250.00 = -11.50 -> short. 11.50 > 10.00 -> exceeds_tolerance. 7 > 5 -> over_limit. 2 failed -> escalate.

Output:
{"store": "Harbor Point", "register": "R-4", "exception_type": "void", "discrepancy": -11.50, "cash_status": "short", "cash_result": "exceeds_tolerance", "exceptions_result": "over_limit", "action": "escalate"}

### Example 2
Input:
Store: Cedar Mill. Register: Lane 2. Expected cash 800.25, counted 802.25, tolerance $5.00. The exception report lists 2 refunds without receipt; the limit is 4.

Work: 802.25 - 800.25 = 2.00 -> over. 2.00 <= 5.00 -> within_tolerance. 2 <= 4 -> within_limit. 0 failed -> no_action.

Output:
{"store": "Cedar Mill", "register": "Lane 2", "exception_type": "refund", "discrepancy": 2.00, "cash_status": "over", "cash_result": "within_tolerance", "exceptions_result": "within_limit", "action": "no_action"}
