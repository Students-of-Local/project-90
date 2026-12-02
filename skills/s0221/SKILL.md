---
name: s0221
description: Turn an audit testing schedule into a detailed JSON findings report (per-item results, exception rate, totals, conclusion).
---

# Audit Findings Report (Project 90, <= 3B Tier)

Input: an audit testing schedule. Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"client":"...","period":"...","area":"...","materiality":0,"items_tested":0,"exception_count":0,"exception_rate_pct":0.0,"total_overstatement":0,"total_understatement":0,"conclusion":"...","item_results":[{"ref":"...","condition":"...","direction":"...","misstatement":0,"significance":"...","recommendation":"..."}]}

`item_results` has ONE entry for EVERY row, in the same order as the schedule.

## Steps

1. `client` and `period`: copy character for character (keep capitals, e.g. `Harbor Supply Co`).
2. `area` is one of: accounts_payable, accounts_receivable, inventory, payroll, fixed_assets.
3. `materiality`: whole dollars, no commas, no $. Keep every digit: `20,000` -> `20000`, `233,000` -> `233000`.
4. For each row copy `ref` exactly. `recorded` = amount in the books. `audited` = amount per source / supported amount.
5. `condition` from the auditor's note (use the note, not the numbers):
   - none: "cleared without exception", "no exception noted"
   - no_support: "no supporting document", "support not located"
   - wrong_period: "recorded in wrong period", "cutoff error"
   - amount_mismatch: "amount differs from source", "does not agree to source"
   - no_approval: "approval missing", "no approval signature"
   - duplicate: "duplicate entry", "duplicate of an earlier item"
6. If condition is none: direction "none", misstatement 0, significance "none", recommendation "none". Ignore the amounts.
7. If condition is NOT none (an exception):
   - diff = recorded - audited.
   - direction: "overstated" if diff > 0, "understated" if diff < 0, "none" if diff = 0.
   - misstatement = diff without its sign (a whole number, 0 allowed).
   - significance: "material" if misstatement >= materiality; else "notable" if misstatement x 2 >= materiality; else "minor". ("minor" also holds when misstatement is 0.)
   - recommendation by condition: no_support -> obtain_support; wrong_period -> correct_cutoff; amount_mismatch -> correct_amount; no_approval -> enforce_approval; duplicate -> reverse_duplicate.
8. `items_tested` = number of rows. `exception_count` = rows whose condition is not none.
9. `exception_rate_pct` = exception_count x 100 / items_tested, rounded to 1 decimal (66.666 -> 66.7).
10. `total_overstatement` = sum of misstatement of rows with direction overstated. `total_understatement` = same for understated.
11. `conclusion` (the name may differ from everyday meaning; use this rule only):
   - no_exceptions: exception_count is 0.
   - misstatement_material: total_overstatement + total_understatement >= materiality.
   - exceptions_immaterial: there are exceptions and that sum is below materiality.
12. Re-check: item_results length = items_tested; numbers are plain numbers (not strings); then answer.

## Traps (Do Not Do These)

- Do not wrap the JSON in ``` fences or add commentary.
- Do not skip clean rows; every row gets an entry.
- Do not put a sign or comma in a number. Do not use quotes around numbers.
- Do not net over- and understatements; totals are gross, one per direction.
- A no_approval or duplicate row can have a diff of 0 or a big diff; still compute it from the amounts.
- Do not invent refs or change their capitals/dashes.

## Example 1
Input:
AUDIT TESTING SCHEDULE
Client: Harbor Supply Co
Period: year ended 31 December 2025
Area: accounts payable disbursement testing
Performance materiality: $5,000
Ref | Recorded | Per source | Auditor note
AP-101 | 12,400 | 12,400 | Cleared without exception
AP-102 | 8,900 | 8,200 | Amount differs from source
AP-103 | 6,150 | 0 | No supporting document
AP-104 | 3,000 | 3,000 | Approval missing
AP-105 | 4,250 | 4,950 | Amount differs from source

Output:
{"client":"Harbor Supply Co","period":"year ended 31 December 2025","area":"accounts_payable","materiality":5000,"items_tested":5,"exception_count":4,"exception_rate_pct":80.0,"total_overstatement":6850,"total_understatement":700,"conclusion":"misstatement_material","item_results":[{"ref":"AP-101","condition":"none","direction":"none","misstatement":0,"significance":"none","recommendation":"none"},{"ref":"AP-102","condition":"amount_mismatch","direction":"overstated","misstatement":700,"significance":"minor","recommendation":"correct_amount"},{"ref":"AP-103","condition":"no_support","direction":"overstated","misstatement":6150,"significance":"material","recommendation":"obtain_support"},{"ref":"AP-104","condition":"no_approval","direction":"none","misstatement":0,"significance":"minor","recommendation":"enforce_approval"},{"ref":"AP-105","condition":"amount_mismatch","direction":"understated","misstatement":700,"significance":"minor","recommendation":"correct_amount"}]}

Why: gross 6850 + 700 = 7550 >= 5000, so misstatement_material. 4 x 100 / 5 = 80.0.

## Example 2
Input:
Client: Delta Mills Ltd | Period: FY2024 | Inventory count testing | Materiality $20,000
INV-01 | book 15,000 | count 15,000 | no exception noted
INV-02 | book 33,000 | count 22,000 | cutoff error
INV-03 | book 2,000 | count 0 | duplicate entry

Output:
{"client":"Delta Mills Ltd","period":"FY2024","area":"inventory","materiality":20000,"items_tested":3,"exception_count":2,"exception_rate_pct":66.7,"total_overstatement":13000,"total_understatement":0,"conclusion":"exceptions_immaterial","item_results":[{"ref":"INV-01","condition":"none","direction":"none","misstatement":0,"significance":"none","recommendation":"none"},{"ref":"INV-02","condition":"wrong_period","direction":"overstated","misstatement":11000,"significance":"notable","recommendation":"correct_cutoff"},{"ref":"INV-03","condition":"duplicate","direction":"overstated","misstatement":2000,"significance":"minor","recommendation":"reverse_duplicate"}]}

Why: 11000 < 20000 but 11000 x 2 = 22000 >= 20000, so notable. 13000 < 20000, so exceptions_immaterial.
