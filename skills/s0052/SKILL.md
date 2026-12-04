---
name: s0052
description: Reconcile a clinical study budget against disbursements and report per-category totals, variances and status.
---

# Budget and Disbursement Reconciliation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys: study_id, currency, categories, total_budgeted, total_disbursed, total_variance.
Each category object has keys: name, budgeted, disbursed, variance, status.
No markdown fences. No extra prose.

## Steps

1. Copy study_id and currency exactly as written, keeping original capitalization.
2. For each budget category, copy its name exactly as written.
3. Read budgeted and disbursed as whole numbers. Remove commas: `233,000` becomes `233000`. Keep every digit.
4. variance = disbursed minus budgeted (negative when under budget).
5. status: `over` when disbursed is greater than budgeted; `under` when disbursed is less than budgeted; `within` only when disbursed equals budgeted exactly. Note: `within` here does not mean merely close; it holds only on exact equality.
6. total_budgeted, total_disbursed and total_variance are sums over all categories.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not round or change any number.
- Do not change capitalization of names (`Harbor Supply Co` stays as written).
- Do not label a near-equal category `within` unless the numbers are exactly equal.

## Examples

### Example 1
Input: Study PRT-0412 (USD). Site Payments budgeted 45,000, disbursed 43,000. Lab Services budgeted 12,000, disbursed 12,000.
Output:
{"study_id": "PRT-0412", "currency": "USD", "categories": [{"name": "Site Payments", "budgeted": 45000, "disbursed": 43000, "variance": -2000, "status": "under"}, {"name": "Lab Services", "budgeted": 12000, "disbursed": 12000, "variance": 0, "status": "within"}], "total_budgeted": 57000, "total_disbursed": 55000, "total_variance": -2000}

### Example 2
Input: Study PRT-0977 (USD). Harbor Supply Co budgeted 8,500, disbursed 9,120.
Output:
{"study_id": "PRT-0977", "currency": "USD", "categories": [{"name": "Harbor Supply Co", "budgeted": 8500, "disbursed": 9120, "variance": 620, "status": "over"}], "total_budgeted": 8500, "total_disbursed": 9120, "total_variance": 620}
