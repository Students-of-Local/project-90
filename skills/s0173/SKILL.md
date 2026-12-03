---
name: s0173
description: Decide which financial documents to gather, which are already held, and which to exclude for a fraud investigation, from a case memo and document tracker.
---

# Gather Investigation Documents (Project 90, <= 3B Tier)

Input: a case memo (subject, related parties, review period) and a tracker with one row per document:
`id | document type | holder | document date | status`.
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"documents": [{"doc_id": "D-01", "action": "gather", "source": "bank"}], "gather_count": 1}

- One entry per tracker row, in the same order as the tracker. Never skip or add rows.
- `doc_id`: copy the id character for character.
- `action` is exactly one of: `gather`, `already_held`, `exclude`.
- `source` is exactly one of: `bank`, `vendor`, `client_accounting`, `tax_authority`, `none`.
- `gather_count`: a whole number, how many rows have action `gather`.

## Steps (do them for each row, stop at the first rule that fits)

1. Type is `Email correspondence` or `Meeting notes` -> action `exclude`, source `none`. (Not a financial document.)
2. Holder is NOT the subject and NOT one of the related parties (compare the full name, letter for letter) -> `exclude`, `none`.
3. Document date is before the review start or after the review end -> `exclude`, `none`. A date equal to the start or the end is INSIDE the period.
4. Otherwise the row is in scope. Status `RECEIVED` or `on file` -> action `already_held`, source `none`.
5. Otherwise (status `OUTSTANDING` or `not yet obtained`) -> action `gather`, and source comes from the type:
   - Bank statement, Cancelled check, Check image, Wire transfer record -> `bank`
   - Invoice -> `vendor`
   - Payroll register, General ledger, Expense report -> `client_accounting`
   - Tax return -> `tax_authority`
6. Count the `gather` rows and write `gather_count`.

## Traps (Do Not Do These)

- `exclude` here means out of scope only. A document that is out of scope is `exclude` even if it is OUTSTANDING.
- `source` is `none` for every row that is not `gather`.
- Dates are YYYY-MM-DD: compare year, then month, then day.
- A similar company name is NOT the subject. `Harbor Supply Inc` is not `Harbor Supply Co`.
- Do not reorder rows. Do not wrap in ``` fences.

## Example

Input:
Case 24-117. Subject: Harbor Supply Co. Related parties: Dale Quist; Quist Holdings LLC.
Review period 2023-01-01 through 2023-12-31.
D-01 | Bank statement | Harbor Supply Co | 2023-03-31 | RECEIVED
D-02 | Invoice | Quist Holdings LLC | 2023-06-15 | OUTSTANDING
D-03 | Wire transfer record | Harbor Supply Co | 2024-02-10 | OUTSTANDING
D-04 | Email correspondence | Harbor Supply Co | 2023-05-02 | RECEIVED
D-05 | Tax return | Northgate Foods | 2023-04-15 | OUTSTANDING
D-06 | Payroll register | Dale Quist | 2023-12-31 | OUTSTANDING

Reasoning: D-01 in scope, received. D-02 in scope, outstanding, invoice -> vendor. D-03 after 2023-12-31. D-04 email. D-05 holder not a party. D-06 date equals the end, in scope, payroll -> client_accounting.

Output:
{"documents": [{"doc_id": "D-01", "action": "already_held", "source": "none"}, {"doc_id": "D-02", "action": "gather", "source": "vendor"}, {"doc_id": "D-03", "action": "exclude", "source": "none"}, {"doc_id": "D-04", "action": "exclude", "source": "none"}, {"doc_id": "D-05", "action": "exclude", "source": "none"}, {"doc_id": "D-06", "action": "gather", "source": "client_accounting"}], "gather_count": 2}
