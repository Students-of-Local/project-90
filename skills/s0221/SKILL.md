---
name: s0221
description: Turn an audit testing workpaper into a detailed JSON findings report (per-item finding, totals, conclusion).
---

# Audit Findings Report (Project 90, <= 3B Tier)

Input: a workpaper with a client name, a period end date, an overall materiality, a clearly-trivial threshold, and a table of tested items.
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"entity":"<client name>","period_end":"YYYY-MM-DD","items":[{"ref":"<ref>","area":"<area>","finding":"<finding>","direction":"<direction>","difference":0.0,"action":"<action>"}],"items_tested":0,"exception_count":0,"material_count":0,"gross_misstatement":0.0,"net_misstatement":0.0,"conclusion":"<conclusion>"}

`items` has one object per tested row, in the same order as the input. Never skip, merge or reorder rows.

## Steps

1. Copy the client name character for character (keep capitals, e.g. `Harbor Supply Co`). Copy the period end date as `YYYY-MM-DD`.
2. Read the two thresholds. Remove `$` and commas: `15,000.00` becomes `15000.00` (each comma hides three digits, keep all of them).
   - materiality = overall materiality (the bigger one).
   - trivial = clearly trivial threshold (the smaller one).
3. For each row read: ref (copy exactly), account, recorded, verified.
   - recorded = amount per the client's ledger / books ("Per ledger", "Per books").
   - verified = amount per audit support ("Per support", "Audited", "Per confirmation/count").
   - Remove commas from both amounts.
4. `area` from the account wording (write the lowercase value on the right):
   - Revenue, Sales -> `revenue`
   - Accounts receivable, A/R -> `receivables`
   - Inventory, Stock count -> `inventory`
   - Accounts payable, A/P -> `payables`
   - Payroll, Wages -> `payroll`
   - Fixed assets, Property and equipment -> `fixed_assets`
   - Cash, Bank -> `cash`
5. `difference` = bigger amount minus smaller amount (never negative), 2 decimals.
6. `direction` (compares the ledger to the support, whatever the account):
   - recorded bigger than verified -> `overstated`
   - recorded smaller than verified -> `understated`
   - equal -> `none`
7. `finding` and `action` from the difference (use exactly this table):
   - difference is 0 -> finding `no_exception`, action `none`
   - above 0 and up to AND INCLUDING trivial -> `trivial`, action `note_only`
   - above trivial and BELOW materiality -> `immaterial`, action `propose_adjustment`
   - materiality or more (equal counts) -> `material`, action `escalate_to_partner`
   Note: `immaterial` does NOT mean "no problem"; it is a real misstatement bigger than trivial that still needs an adjustment.
8. Totals:
   - `items_tested` = number of rows.
   - `exception_count` = rows whose finding is not `no_exception`.
   - `material_count` = rows whose finding is `material`.
   - `gross_misstatement` = sum of all `difference` values.
   - `net_misstatement` = (sum of differences of `overstated` rows) minus (sum of differences of `understated` rows). It can be negative; keep the minus sign.
9. `conclusion` uses gross_misstatement:
   - gross below materiality -> `unmodified`
   - gross at or above materiality but below 3 times materiality -> `qualified`
   - gross at or above 3 times materiality -> `adverse`
10. Check: counts match the rows, every ref is copied exactly, no row missing. Then answer with the JSON only.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not use thousands separators or `$` in numbers.
- Do not invent rows, refs or fields. Do not sort rows.
- Do not decide direction from the account type: only compare recorded to verified.
- A difference exactly equal to trivial is `trivial`; exactly equal to materiality is `material`.
- Numbers are JSON numbers (no quotes). Counts are whole numbers.

## Example 1

Input:
```
AUDIT WORKPAPER 4.2 - Substantive testing summary
Client: Harbor Supply Co
Fiscal year ended 2025-12-31
Overall materiality: $5,000.00   Clearly trivial: $250.00
Ref   | Account              | Per ledger | Per support
T-101 | Accounts receivable  | 12,400.00  | 12,400.00
T-102 | Inventory            | 48,250.00  | 46,900.00
T-103 | Sales                | 91,000.00  | 91,180.00
T-104 | Payroll              | 22,000.00  | 16,800.00
```
Work: T-101 diff 0. T-102 diff 1350, ledger higher -> overstated, between 250 and 5000 -> immaterial. T-103 diff 180, ledger lower -> understated, 180 <= 250 -> trivial. T-104 diff 5200 >= 5000 -> material, overstated.
gross = 0+1350+180+5200 = 6730. net = 1350 + 5200 - 180 = 6370. 6730 is >= 5000 and < 15000 -> qualified.

Output:
{"entity":"Harbor Supply Co","period_end":"2025-12-31","items":[{"ref":"T-101","area":"receivables","finding":"no_exception","direction":"none","difference":0.0,"action":"none"},{"ref":"T-102","area":"inventory","finding":"immaterial","direction":"overstated","difference":1350.0,"action":"propose_adjustment"},{"ref":"T-103","area":"revenue","finding":"trivial","direction":"understated","difference":180.0,"action":"note_only"},{"ref":"T-104","area":"payroll","finding":"material","direction":"overstated","difference":5200.0,"action":"escalate_to_partner"}],"items_tested":4,"exception_count":3,"material_count":1,"gross_misstatement":6730.0,"net_misstatement":6370.0,"conclusion":"qualified"}

## Example 2 (cents, negative net, clean conclusion)

Input: client Quillon Tools Ltd, year end 2026-06-30, materiality 1,200.50, trivial 60.00. Rows: B-8 | A/P | 8,100.00 | 8,190.75 ; B-9 | Bank | 3,310.25 | 3,310.25.
Work: B-8 diff 90.75, ledger lower -> understated, above 60 and below 1200.50 -> immaterial. B-9 diff 0. gross 90.75 < 1200.50 -> unmodified. net = 0 - 90.75 = -90.75.

Output:
{"entity":"Quillon Tools Ltd","period_end":"2026-06-30","items":[{"ref":"B-8","area":"payables","finding":"immaterial","direction":"understated","difference":90.75,"action":"propose_adjustment"},{"ref":"B-9","area":"cash","finding":"no_exception","direction":"none","difference":0.0,"action":"none"}],"items_tested":2,"exception_count":1,"material_count":0,"gross_misstatement":90.75,"net_misstatement":-90.75,"conclusion":"unmodified"}
