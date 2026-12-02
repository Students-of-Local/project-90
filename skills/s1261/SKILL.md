---
name: s1261
description: Decide whether to approve new credit from a customer's credit record and payment history under the stated standard.
---

# Credit Approval Decision

You extract the facts and copy them into JSON. A script (render.py) applies the rules and prints the final answer, so the numbers you copy must be exact.

## Output Format

Return one JSON object with exactly these keys, in this order:

{"customer_name": "<name>", "late_payments_90d": <int>, "missed_payments_12m": <int>, "utilization_pct": <number>, "months_history": <int>, "derogatory_marks": <int>, "standard": "strict" or "standard", "decision": "approve" or "deny", "reason": "<reason value>"}

No markdown fences. No extra text.

## Steps

1. Copy the customer name character for character with its original capitalization (for example `Harbor Supply Co`, `Felix Nakamura`), even when it starts the input or a sentence.
2. Copy these numbers from the record (labels vary between records):
   - late_payments_90d: payments 90+ days late in the last 24 months.
   - missed_payments_12m: missed payments in the last 12 months.
   - utilization_pct: revolving utilization as a plain number (`46.2 percent` or `46.2%` becomes 46.2).
   - months_history: months of credit history (age of file, months of history).
   - derogatory_marks: count of derogatory items / public records / collections.
   - standard: `strict` if the text says strict standard/criteria, otherwise `standard`.
3. If a number has thousands separators, keep every digit: `233,000` becomes `233000`.
4. Fill decision and reason with the first rule that fires (check in this order, stop at the first hit):
   a. derogatory_marks >= 1: deny, derogatory_marks_present.
   b. months_history < 24: deny, insufficient_history.
   c. late_payments_90d > limit: deny, late_payments_exceed_limit. Limit is 0 under strict, 1 under standard.
   d. missed_payments_12m > limit: deny, missed_payments_exceed_limit. Limit is 0 under strict, 2 under standard.
   e. utilization_pct > limit: deny, utilization_too_high. Limit is 35 under strict, 60 under standard. Exactly equal to the limit does NOT fire.
   f. none fired: approve, meets_standard.
5. Check the output against the Output Format before answering.

## Traps

- Late payments (rule c) is checked before missed payments (rule d), even if both exceed their limits.
- Strict limits are 0: a single late or missed payment under strict is a deny.
- Short history (under 24 months) is a deny even when everything else is good.
- Do not wrap output in ``` fences. Do not change the capitalization of the name. Do not invent fields.

## Examples

### Example 1
Input: Customer Harbor Supply Co. Standard criteria. Late 90+ days: 0. Missed in 12 months: 1. Utilization 42%. History 60 months. Derogatory marks: 0.
Output:
{"customer_name": "Harbor Supply Co", "late_payments_90d": 0, "missed_payments_12m": 1, "utilization_pct": 42, "months_history": 60, "derogatory_marks": 0, "standard": "standard", "decision": "approve", "reason": "meets_standard"}

### Example 2
Input: Dana Whitfield, strict standard. Late 90+ days: 1. Missed in 12 months: 0. Utilization 20%. History 96 months. Derogatory marks: 0.
Output:
{"customer_name": "Dana Whitfield", "late_payments_90d": 1, "missed_payments_12m": 0, "utilization_pct": 20, "months_history": 96, "derogatory_marks": 0, "standard": "strict", "decision": "deny", "reason": "late_payments_exceed_limit"}

If render.py prints a FIX line, correct the named field and answer again.
