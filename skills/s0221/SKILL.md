---
name: s0221
description: Turn an audit testing workpaper (ledger vs audited amounts, notes, materiality) into a precise JSON audit findings report.
---

# Audit Findings Report (Project 90, <= 3B Tier)

Input: a workpaper with a client name, a materiality figure, a clearly trivial threshold, and a table of tested items (reference, recorded/ledger amount, audited amount, a note on the cause).
Output: ONE JSON object. No markdown fences, no prose before or after.

## Output Format

{"client": "<client name>", "findings": [{"ref": "<ref>", "direction": "...", "amount": 0, "severity": "...", "action": "..."}], "exception_count": 0, "total_absolute": 0, "net_misstatement": 0, "conclusion": "..."}

All amounts are whole-dollar integers: no $, no commas, no decimals, no quotes.

## Steps

1. Copy the client name and every item ref exactly as written. One finding per item, in the same order as the input.
2. For each item compute diff = recorded - audited (ledger amount minus audited amount).
3. direction: diff > 0 -> "overstated"; diff < 0 -> "understated"; diff = 0 -> "agreed".
4. amount = the diff without its sign (always 0 or more).
5. severity (check in this order, use the first that fits):
   - amount = 0 -> "none"
   - amount <= trivial threshold -> "trivial"
   - amount >= materiality -> "material"
   - otherwise -> "reportable"
6. action: if amount = 0 -> "no_action". Otherwise look at the note:
   - pricing error / price differs from contract -> "correct_price"
   - cut-off error / recorded in wrong period -> "move_period"
   - no supporting document / unsupported -> "obtain_support"
   - duplicate posting / posted twice -> "reverse_entry"
   - other difference / unexplained / anything else -> "investigate"
7. exception_count = number of items whose amount is not 0.
8. total_absolute = sum of all item amounts (step 4).
9. net_misstatement = sum of all diffs with their signs (overstated adds, understated subtracts). It can be negative.
10. conclusion:
   - total_absolute >= materiality -> "material_misstatement"
   - else total_absolute > 0 -> "exceptions_noted"
   - else -> "no_exceptions"
11. Re-check: findings count equals the number of table rows; sums re-added; every word is one of the allowed values.

## Allowed words

- direction: overstated, understated, agreed
- severity: none, trivial, reportable, material
- action: no_action, correct_price, move_period, obtain_support, reverse_entry, investigate
- conclusion: no_exceptions, exceptions_noted, material_misstatement

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add any explanation.
- Do not write amounts with $ or commas (write 12400, not "$12,400").
- Do not make amount negative; the sign lives in direction and net_misstatement.
- Do not skip items that agree; they still get a finding (agreed, 0, none, no_action).
- Do not reorder or rename refs. Do not invent items or extra keys.
- Trivial items still count in exception_count, total_absolute and net_misstatement.
- Use the materiality figure and trivial threshold from the workpaper header, not other numbers.
- A difference exactly equal to the trivial threshold is "trivial"; exactly equal to materiality is "material".

## Example

Input:

AUDIT WORKPAPER - Accounts payable invoice testing
Client: Harlow Tools Ltd
Materiality: $5,000    Clearly trivial threshold: $250

Ref      | Ledger amount | Audited amount | Auditor note
AP-1041  | $12,400       | $12,400        | agreed to support
AP-1042  | $8,150        | $7,900         | pricing error
AP-1043  | $3,000        | $5,600         | cut-off error
AP-1044  | $14,200       | $8,000         | duplicate posting

Work: AP-1041 diff 0. AP-1042 diff +250 (trivial, because 250 <= 250). AP-1043 diff -2600 (reportable, 250 < 2600 < 5000). AP-1044 diff +6200 (material, 6200 >= 5000). exception_count 3. total_absolute 0+250+2600+6200 = 9050. net 250-2600+6200 = 3850. 9050 >= 5000 so material_misstatement.

Output:

{"client": "Harlow Tools Ltd", "findings": [{"ref": "AP-1041", "direction": "agreed", "amount": 0, "severity": "none", "action": "no_action"}, {"ref": "AP-1042", "direction": "overstated", "amount": 250, "severity": "trivial", "action": "correct_price"}, {"ref": "AP-1043", "direction": "understated", "amount": 2600, "severity": "reportable", "action": "move_period"}, {"ref": "AP-1044", "direction": "overstated", "amount": 6200, "severity": "material", "action": "reverse_entry"}], "exception_count": 3, "total_absolute": 9050, "net_misstatement": 3850, "conclusion": "material_misstatement"}
