---
name: s0221
description: Turn an audit workpaper summary into a detailed JSON audit findings report (difference, direction, severity, cause, recommendation per account, totals, conclusion).
---

# Audit Findings Report (Project 90, <= 3B Tier)

Input: a workpaper summary with the client, the period end, overall materiality,
a clearly trivial threshold, and one row per account (ref, account, per books,
per audit, note).
Output: ONE JSON object. No markdown fences. No text before or after it.

## Output Format (keys in this order)

{"client": "...", "period_end": "...",
 "findings": [{"ref": "...", "account": "...", "cause": "...", "difference": 0.0,
   "direction": "...", "severity": "...", "recommendation": "..."}],
 "finding_count": 0, "material_count": 0,
 "net_misstatement": 0.0, "total_absolute_misstatement": 0.0,
 "conclusion": "..."}

## Steps

1. Copy client, period_end, ref and account character for character, with the
   original capital letters (`Harbor Supply Co`, `Accounts Receivable`, `C-1`).
   period_end has no label: `December 31, 2024`, not `Period ended: ...`.
2. Write numbers without `$` and without commas. Keep every digit:
   `120,400.00` becomes `120400.00`, `1,250,000.00` becomes `1250000.00`.
   Each comma stands for three more digits.
3. One finding per row, in the same order as the rows. Never skip a row, even if
   its two balances agree.
4. difference = per books MINUS per audit (2 decimals). It can be negative.
5. direction (by the sign of difference):
   - `overstated`: difference is above 0 (books are higher than audit).
   - `understated`: difference is below 0 (books are lower than audit).
   - `none`: difference is exactly 0.
6. severity: let A = the difference without its sign.
   - `none`: A is 0.
   - `trivial`: A is above 0 and A <= the clearly trivial threshold.
   - `below_materiality`: A is above the trivial threshold and A < overall materiality.
   - `material`: A >= overall materiality (equal counts as material).
   Note: `below_materiality` means a real error that is under materiality, not zero.
7. recommendation (from severity):
   `none` -> `no_action`; `trivial` -> `log_only`;
   `below_materiality` -> `propose_adjustment`; `material` -> `require_adjustment`.
8. cause, from the row note:
   - `cutoff_error`: note says cutoff or recorded in the wrong period.
   - `unrecorded_item`: note says unrecorded or not recorded.
   - `misclassification`: note says misclassified or reclass.
   - `valuation_error`: note says valuation, write-down or impairment.
   - `no_cause_noted`: note says agreed to support, no cause noted or no exception.
9. finding_count = number of findings whose difference is not 0.
   material_count = number of findings whose severity is `material`.
   net_misstatement = sum of all differences (signs kept).
   total_absolute_misstatement = sum of all A values (signs removed).
10. conclusion:
   - `adjustment_required`: material_count is above 0, OR total_absolute_misstatement >= overall materiality.
   - else `exceptions_noted`: finding_count is above 0.
   - else `no_exceptions`.
11. Re-check: findings count equals rows count; every enum word is spelled exactly
   as above; numbers are JSON numbers, not strings.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not compute audit MINUS books. It is books MINUS audit.
- Do not drop rows with difference 0. Do not reorder rows.
- Do not put `$`, commas or quotes around numbers.
- Do not write words like `immaterial`, `high`, `adjust`: use only the listed values.
- Do not use the trivial threshold for the conclusion; it uses overall materiality.

## Example 1

Input:
AUDIT WORKPAPER SUMMARY
Client: Harbor Supply Co
Period ended: December 31, 2024
Overall materiality: $50,000.00
Clearly trivial threshold: $2,500.00

Ref | Account | Per books | Per audit | Note
C-1 | Cash | 120,400.00 | 120,400.00 | agreed to support
D-2 | Accounts Receivable | 312,750.00 | 305,250.00 | cutoff: sales recorded in the wrong period
K-1 | Accounts Payable | 88,200.00 | 142,200.00 | unrecorded supplier invoices
G-4 | Prepaid Insurance | 9,800.00 | 8,300.00 | valuation of unexpired premium

Work:
- Cash: 120400.00 - 120400.00 = 0 -> none, none, no_action.
- Accounts Receivable: 312750.00 - 305250.00 = 7500.00 -> overstated; 7500 > 2500 and < 50000 -> below_materiality, propose_adjustment.
- Accounts Payable: 88200.00 - 142200.00 = -54000.00 -> understated; A = 54000 >= 50000 -> material, require_adjustment.
- Prepaid Insurance: 9800.00 - 8300.00 = 1500.00 -> overstated; 1500 <= 2500 -> trivial, log_only.
- finding_count 3, material_count 1, net = 7500 - 54000 + 1500 = -45000.00, total absolute = 7500 + 54000 + 1500 = 63000.00; material_count > 0 -> adjustment_required.

Output:
{"client": "Harbor Supply Co", "period_end": "December 31, 2024", "findings": [{"ref": "C-1", "account": "Cash", "cause": "no_cause_noted", "difference": 0.0, "direction": "none", "severity": "none", "recommendation": "no_action"}, {"ref": "D-2", "account": "Accounts Receivable", "cause": "cutoff_error", "difference": 7500.0, "direction": "overstated", "severity": "below_materiality", "recommendation": "propose_adjustment"}, {"ref": "K-1", "account": "Accounts Payable", "cause": "unrecorded_item", "difference": -54000.0, "direction": "understated", "severity": "material", "recommendation": "require_adjustment"}, {"ref": "G-4", "account": "Prepaid Insurance", "cause": "valuation_error", "difference": 1500.0, "direction": "overstated", "severity": "trivial", "recommendation": "log_only"}], "finding_count": 3, "material_count": 1, "net_misstatement": -45000.0, "total_absolute_misstatement": 63000.0, "conclusion": "adjustment_required"}

## Example 2 (no material item, but errors add up)

Input rows (materiality $10,000.00, trivial $500.00):
R-1 | Inventory | 40,000.00 | 36,000.00 | misclassified to supplies
R-2 | Supplies | 3,000.00 | 8,500.00 | reclass from inventory

Work: R-1 difference 4000.00, overstated, below_materiality. R-2 difference -5500.00,
understated, below_materiality. finding_count 2, material_count 0, net -1500.00,
total absolute 9500.00. 9500 < 10000 and material_count 0 -> exceptions_noted.
