---
name: s1056
description: Code each line item of a financial document to the account code given by the company coding table.
---

# Code Documents According to Company Procedures (s1056)

## Output Format

Return only a JSON object with keys `document_id` and `coded_lines`. No markdown fences, no prose.

## Steps

1. Read `document_id` exactly as printed.
2. For each line in order, read its category.
3. Look up the category in the coding table and copy the account code as a string.
4. Copy the line description exactly, keeping original capitalization.
5. Copy the amount, removing thousands separators but keeping every digit.
6. Output lines in the same order as the input.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of descriptions (keep `Taxi to client site`, not `taxi`).
- Do not drop digits when removing commas: `1,250` becomes `1250`.
- Do not invent account codes not in the coding table.

## Examples

### Example 1
Input:
Document INV-4471 from Harbor Supply Co.
Line: Printer paper, 10 reams | category office | 84
Line: Taxi to client site | category travel | 36
Coding table: office 6100, travel 6200, software 6300, maintenance 6400.
Output:
{"document_id": "INV-4471", "coded_lines": [{"description": "Printer paper, 10 reams", "account_code": "6100", "amount": 84}, {"description": "Taxi to client site", "account_code": "6200", "amount": 36}]}

### Example 2
Input:
Document REC-0093 from Northgate Tools Ltd.
Line: Annual license renewal | category software | 1250
Coding table: office 6100, travel 6200, software 6300, maintenance 6400.
Output:
{"document_id": "REC-0093", "coded_lines": [{"description": "Annual license renewal", "account_code": "6300", "amount": 1250}]}
