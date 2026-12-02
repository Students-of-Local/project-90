---
name: s1261
description: Decide whether to approve new credit from a customer's credit record and payment history under the stated standard.
---

# Credit Approval Decision (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:
{"customer_name": "<name>", "decision": "approve" or "deny", "reason": "<reason value>"}

No markdown fences. No extra text.

## Steps

1. Find the customer name. Copy it character for character with original capitalization.
2. Find these values: late payments 90+ days (last 24 months), missed payments (last 12 months), utilization percent, months of history, derogatory marks, and which standard applies (strict or standard).
3. Remove thousands separators from numbers but keep every digit.
4. Apply the rules in order. The first rule that fires gives the reason. If none fires, the decision is approve.
   a. If derogatory marks is 1 or more: deny, reason derogatory_marks_present.
   b. If months of history is less than 24: deny, reason insufficient_history.
   c. If late payments 90+ days is greater than the limit: deny, reason late_payments_exceed_limit. Limit is 0 under strict, 1 under standard.
   d. If missed payments in 12 months is greater than the limit: deny, reason missed_payments_exceed_limit. Limit is 0 under strict, 2 under standard.
   e. If utilization percent is greater than the limit: deny, reason utilization_too_high. Limit is 35 under strict, 60 under standard. A value exactly equal to the limit does not fire this rule.
   f. Otherwise approve, reason meets_standard.
5. Check the output against the Output Format before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of the customer name.
- Do not treat a value equal to a limit as over the limit.
- Do not invent fields.

## Examples

### Example 1
Input: Customer Harbor Supply Co. Standard criteria. Late 90+ days: 0. Missed in 12 months: 1. Utilization 42%. History 60 months. Derogatory marks: 0.
Output:
{"customer_name": "Harbor Supply Co.", "decision": "approve", "reason": "meets_standard"}

### Example 2
Input: Dana Whitfield, strict standard. Late 90+ days: 1. Missed in 12 months: 0. Utilization 20%. History 96 months. Derogatory marks: 0.
Output:
{"customer_name": "Dana Whitfield", "decision": "deny", "reason": "late_payments_exceed_limit"}
