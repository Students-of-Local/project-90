---
name: s0124
description: Read a revenue-agent examination workpaper and decide whether the taxpayer's accounting method is appropriate and compliant, as one JSON object.
---

# Accounting Method Compliance Finding (Project 90, <= 3B Tier)

You get an examination workpaper about one taxpayer. You answer with ONE JSON object.
No markdown fences. No extra words before or after the JSON.

## Output Format

{"taxpayer": "<name>", "receipts_test": "<value>", "required_method": "<value>", "method_appropriate": "<value>", "issue": "<value>", "finding": "<value>"}

All six keys, in this order, every value in double quotes.

## Allowed values (exact rules)

- receipts_test: `at_or_under_limit` or `over_limit`
  - `at_or_under_limit` when the 3-year average gross receipts are LESS THAN OR EQUAL TO the limit. Equal counts as `at_or_under_limit`.
  - `over_limit` ONLY when the average is strictly bigger than the limit.
- required_method: `accrual_required` or `any_method_allowed`
- method_appropriate: `appropriate` or `not_appropriate`
- issue: `none`, `method_not_permitted`, `unapproved_change`, `books_differ`
- finding: `compliant` or `noncompliant`

## Steps (do them in this order)

1. Find the taxpayer name. Copy it character for character, with its capital letters, suffix (Co, Inc, LLC) and punctuation. Example: `Harbor Supply Co`.
2. Find these items in the workpaper. Labels vary; look for the meaning:
   - ENTITY: C corporation, S corporation, partnership, sole proprietorship, or tax shelter.
   - AVG: the average annual gross receipts of the three prior years. Use the 3-year AVERAGE line, not a single year's receipts, not net income, not the current-year figure.
   - LIMIT: the statutory gross receipts limit (Section 448(c) test / small business threshold).
   - INVENTORY: merchandise inventory is an income-producing factor (material) or no inventory (none).
   - METHOD: the method used on the return: cash, accrual, or hybrid (also called combination).
   - BOOKS: books use the same method as the return, or a different one.
   - CHANGE: no change, change with consent (approved), or change without consent (unapproved).
3. Compare AVG to LIMIT. Remove `$` and commas first (`31,000,000` is `31000000`: each comma = 3 more digits).
   - More digits means bigger. With the same number of digits, compare digit by digit from the left.
   - AVG bigger than LIMIT: receipts_test = `over_limit`. Otherwise (smaller or equal): `at_or_under_limit`.
4. required_method: take the FIRST rule that matches.
   - Rule A: ENTITY is tax shelter: `accrual_required`.
   - Rule B: ENTITY is C corporation AND receipts_test is `over_limit`: `accrual_required`.
   - Rule C: INVENTORY is material AND receipts_test is `over_limit`: `accrual_required`.
   - Otherwise: `any_method_allowed`.
   (S corporation, partnership and sole proprietorship are only caught by Rule A or Rule C.)
5. method_appropriate:
   - If required_method is `accrual_required` and METHOD is not exactly accrual: `not_appropriate`.
     Here hybrid and cash BOTH fail; hybrid does NOT count as accrual.
   - Otherwise: `appropriate`. (If any_method_allowed, cash, accrual and hybrid are all fine.)
6. issue: take the FIRST that matches.
   - method_appropriate is `not_appropriate`: `method_not_permitted`.
   - CHANGE is unapproved (change without consent): `unapproved_change`.
   - BOOKS is different: `books_differ`.
   - Otherwise: `none`.
   A change WITH consent (approved) is not an issue.
7. finding: `compliant` if issue is `none`; otherwise `noncompliant`.
8. Write the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add explanations.
- Do not change the taxpayer name (no lower-casing, no dropping `Co` / `Inc` / `LLC`).
- Do not use a single year's receipts instead of the 3-year average.
- Do not call equal amounts `over_limit`.
- Do not treat hybrid as accrual.
- Do not apply the size test to a tax shelter: it needs accrual at any size.
- An S corporation, partnership or sole proprietor with no inventory problem may use cash even when receipts are over the limit.
- Do not invent keys or values not listed above.

## Example 1

Input:
EXAMINATION WORKPAPER - Revenue Agent file 22-418
Taxpayer: Harbor Supply Co (Form 1120, C corporation)
Gross receipts: Year 1 40,100,000; Year 2 43,900,000; Year 3 43,500,000
3-year average gross receipts: 42,500,000
Section 448(c) limit for the year: 31,000,000
The company carries merchandise inventory. Return filed on the cash method.
Books kept on the same method as the return. No change in method.

Work: AVG 42500000 is bigger than LIMIT 31000000, so over_limit. C corporation and over_limit: Rule B, accrual_required. METHOD is cash, so not_appropriate. First issue: method_not_permitted. Finding: noncompliant.

Output:
{"taxpayer": "Harbor Supply Co", "receipts_test": "over_limit", "required_method": "accrual_required", "method_appropriate": "not_appropriate", "issue": "method_not_permitted", "finding": "noncompliant"}

## Example 2

Input:
Taxpayer: Quillon Design LLC - partnership, services only, no inventory.
Avg annual gross receipts (prior 3 yrs): $1,250,000. Limit: $31,000,000.
Method on return: accrual basis. Books do not agree with return.
Change filed with consent (Form 3115 consent granted).

Work: 1250000 is smaller than 31000000, so at_or_under_limit. Partnership, no inventory, not a tax shelter: any_method_allowed. Accrual is fine: appropriate. Change approved is no issue; books different: books_differ. Finding: noncompliant.

Output:
{"taxpayer": "Quillon Design LLC", "receipts_test": "at_or_under_limit", "required_method": "any_method_allowed", "method_appropriate": "appropriate", "issue": "books_differ", "finding": "noncompliant"}

## Example 3

Input:
Taxpayer: Delmar Foods Inc, S corporation, carries merchandise inventory.
3-year average gross receipts 31,000,000; limit 31,000,000.
Method used: hybrid method. Books agree with return. No change in method.

Work: equal, so at_or_under_limit. S corporation, no shelter, not over_limit: any_method_allowed. appropriate, issue none, compliant.

Output:
{"taxpayer": "Delmar Foods Inc", "receipts_test": "at_or_under_limit", "required_method": "any_method_allowed", "method_appropriate": "appropriate", "issue": "none", "finding": "compliant"}
