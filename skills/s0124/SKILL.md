---
name: s0124
description: Review a taxpayer's accounting-records excerpt and decide, with fixed rules, whether the accounting method is appropriate and statutory-compliant; answer as one JSON object.
---

# Accounting Method Review (Project 90, <= 3B Tier)

You examine an excerpt of a taxpayer's accounting records. You total the gross receipts, test them against the limit, name the code section, and decide if the method is appropriate and compliant.

## Output Format

Reply with ONE JSON object. No ``` fences. No other text. Exactly these 6 keys, in this order:

{"taxpayer":"Harbor Supply Co","three_year_receipts_total":95500000,"limit_test":"over_limit","governing_provision":"IRC 448","method_appropriate":"not_appropriate","finding":"wrong_method"}

- taxpayer: the name copied character for character, same capitalization (Harbor Supply Co).
- three_year_receipts_total: a whole number, digits only, no commas, no $.
- The other four are words from the lists below, copied exactly.

## Steps

1. Find the taxpayer name. Copy it exactly.
2. Find the entity type: C corporation, S corporation, or sole proprietorship.
3. Find whether the taxpayer carries inventory held for sale (inventory) or not (no inventory).
4. Find the method used: cash, accrual, or hybrid.
5. Find whether the method is the same as the prior-year return, or was changed without Form 3115.
6. Find the three yearly gross receipts and the gross receipts limit. Remove commas and keep every digit: 28,400,000 becomes 28400000 (groups 28 / 400 / 000, so 8 digits). 4,100,000 becomes 4100000.
7. three_year_receipts_total = oldest + middle + latest. Add carefully, digit by digit.
8. limit_test: multiply the limit by 3. Compare with the total.
   - total is GREATER than limit x 3 -> over_limit
   - total is less than OR EQUAL to limit x 3 -> at_or_under_limit (equal is NOT over)
9. governing_provision (take the first rule that fits):
   - C corporation AND over_limit -> IRC 448
   - has inventory AND over_limit (any other entity) -> IRC 471
   - anything else -> IRC 446
10. method_appropriate: find the permitted methods, then see if the method used is in the list.
   - IRC 448: only accrual is permitted.
   - IRC 471: accrual or hybrid is permitted (cash is NOT).
   - IRC 446: cash, accrual and hybrid are all permitted.
   Method in list -> appropriate. Not in list -> not_appropriate.
11. finding (take the first rule that fits):
   - method_appropriate is not_appropriate -> wrong_method
   - method was changed without Form 3115 -> unapproved_change
   - otherwise -> compliant

## Enum meanings (exact rules)

- at_or_under_limit: total <= 3 x limit. Equal counts here.
- over_limit: total > 3 x limit.
- wrong_method: the method used is not permitted. This beats unapproved_change.
- unapproved_change: method is permitted, but it was changed from the prior-year return with no Form 3115.
- compliant: method permitted and unchanged.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not drop digits from numbers. Do not write commas or $.
- Do not change the name's capitalization or drop a suffix like Co.
- Under the limit, no method is wrong: even cash by a C corporation is appropriate.
- An S corporation or sole proprietorship over the limit with NO inventory is IRC 446, all methods permitted.
- Do not use the limit alone: always add all three years first.

## Examples

### Example 1
Input:
Exam file. Taxpayer: Harbor Supply Co, a C corporation that carries inventory. Books kept on the cash method, same method as the prior-year return. Gross receipts: 2021 28,400,000; 2022 31,900,000; 2023 35,200,000. Limit for the year under exam: 30,000,000.
Work: total = 28400000 + 31900000 + 35200000 = 95500000. Limit x 3 = 90000000. 95500000 > 90000000 so over_limit. C corporation and over -> IRC 448. Only accrual permitted; cash used -> not_appropriate -> wrong_method.
Output:
{"taxpayer":"Harbor Supply Co","three_year_receipts_total":95500000,"limit_test":"over_limit","governing_provision":"IRC 448","method_appropriate":"not_appropriate","finding":"wrong_method"}

### Example 2
Input:
Taxpayer: Delmar Tile Works, sole proprietorship, carries inventory. Hybrid method, method changed from the prior-year return, changed without Form 3115. Receipts: 4,100,000 / 4,350,000 / 4,900,000. Limit: 31,000,000.
Work: total = 4100000 + 4350000 + 4900000 = 13350000. Limit x 3 = 93000000. Under -> at_or_under_limit. Provision IRC 446, all methods permitted -> appropriate. Method changed -> unapproved_change.
Output:
{"taxpayer":"Delmar Tile Works","three_year_receipts_total":13350000,"limit_test":"at_or_under_limit","governing_provision":"IRC 446","method_appropriate":"appropriate","finding":"unapproved_change"}

### Example 3
Input:
Taxpayer: Pinecrest Outfitters Inc, S corporation, carries inventory. Cash basis, same method as the prior-year return. Receipts: 33,000,000; 30,000,000; 33,000,000. Limit: 32,000,000.
Work: total = 96000000. Limit x 3 = 96000000. Equal -> at_or_under_limit. Provision IRC 446. Cash permitted -> appropriate. Unchanged -> compliant.
Output:
{"taxpayer":"Pinecrest Outfitters Inc","three_year_receipts_total":96000000,"limit_test":"at_or_under_limit","governing_provision":"IRC 446","method_appropriate":"appropriate","finding":"compliant"}

### Example 4
Input:
Taxpayer: Redfern Hardware, sole proprietor, inventory held for sale. Cash method, same method as the prior-year return. Receipts: 40,000,000; 41,000,000; 42,000,000. Limit: 30,000,000.
Work: total = 123000000 > 90000000 -> over_limit. Not a C corporation but has inventory -> IRC 471. Cash not permitted -> not_appropriate -> wrong_method.
Output:
{"taxpayer":"Redfern Hardware","three_year_receipts_total":123000000,"limit_test":"over_limit","governing_provision":"IRC 471","method_appropriate":"not_appropriate","finding":"wrong_method"}
