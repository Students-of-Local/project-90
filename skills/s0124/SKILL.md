---
name: s0124
description: Decide whether a taxpayer's accounting method is appropriate and compliant, and answer with one fixed JSON object.
---

# Accounting Method Compliance Finding (Project 90, <= 3B Tier)

You are a tax examiner. The input is a short examiner file about one taxpayer. It names the
method used on the books, the method used on the return, whether the method was changed,
whether consent was filed, the average gross receipts, and the statutory threshold.
You answer with ONE JSON object and nothing else.

## Output Format

Exactly these five keys, in this order. No ``` fences, no extra words.

{"taxpayer": "<name copied exactly>", "determination": "<compliant|noncompliant>", "finding": "<finding code>", "action": "<action code>", "excess_thousands": <integer>}

## Steps (follow in order, stop at the first rule that matches)

1. Copy the taxpayer name exactly as written in the input.
2. Find the BOOKS method and the RETURN method (cash, accrual or hybrid).
   If they differ -> finding = books_return_mismatch. Go to step 7.
3. If the method was changed AND no consent was filed -> finding = unapproved_change. Go to step 7.
4. If the return method is accrual -> finding = accrual_permitted. Go to step 7.
5. The method is cash or hybrid. Compare receipts with the threshold (same units, thousands).
   Receipts strictly greater than threshold -> finding = over_threshold.
6. Otherwise (receipts equal to or below threshold) -> finding = within_threshold.
7. Fill the other fields from this table:

| finding | determination | action | excess_thousands |
|---|---|---|---|
| books_return_mismatch | noncompliant | reconcile_records | 0 |
| unapproved_change | noncompliant | require_form_3115 | 0 |
| accrual_permitted | compliant | accept_method | 0 |
| over_threshold | noncompliant | require_accrual | receipts minus threshold |
| within_threshold | compliant | accept_method | 0 |

8. excess_thousands is a whole number with no quotes and no decimal point.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not put numbers in quotes. Do not add a $ sign or commas.
- Do not compute an excess unless the finding is over_threshold.
- A mismatch between books and return beats every other rule.
- Receipts exactly equal to the threshold are NOT over it.
- Do not invent other finding or action words; use only the codes in the table.

## Examples

### Example 1 (over threshold)
Input:
Taxpayer: Alder Print Shop. Books are kept on the cash method and the return was filed on the cash method. There was no change in method. Average gross receipts: 42000 (thousands of dollars). Statutory threshold for the cash method: 30000 (thousands).
Output:
{"taxpayer": "Alder Print Shop", "determination": "noncompliant", "finding": "over_threshold", "action": "require_accrual", "excess_thousands": 12000}

### Example 2 (mismatch)
Input:
Taxpayer: Birch Hollow Farms. Books use the accrual method but the return uses the cash method. No change in method. Average gross receipts: 8000 (thousands). Threshold: 30000 (thousands).
Output:
{"taxpayer": "Birch Hollow Farms", "determination": "noncompliant", "finding": "books_return_mismatch", "action": "reconcile_records", "excess_thousands": 0}

### Example 3 (unapproved change)
Input:
Taxpayer: Cedar Point Tools. Books and return both use the accrual method. The taxpayer changed its method this year and no consent was filed. Average gross receipts: 5000 (thousands). Threshold: 30000 (thousands).
Output:
{"taxpayer": "Cedar Point Tools", "determination": "noncompliant", "finding": "unapproved_change", "action": "require_form_3115", "excess_thousands": 0}

### Example 4 (within threshold)
Input:
Taxpayer: Dune Street Cafe. Books and return both use the cash method. No change in method. Average gross receipts: 30000 (thousands). Threshold: 30000 (thousands).
Output:
{"taxpayer": "Dune Street Cafe", "determination": "compliant", "finding": "within_threshold", "action": "accept_method", "excess_thousands": 0}
