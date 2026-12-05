---
name: s1056
description: Code each line of a bookkeeping voucher to its ledger account using the company coding procedure and report the coded total.
---

# Code Documents According to Company Procedures (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no markdown fences, no prose:

{"document_no": "<voucher number>", "period": "<period>", "lines": [{"description": "<description>", "account_code": "<code>", "amount": <number>}], "total": <number>}

## Steps

1. Copy the voucher number and period exactly as printed.
2. For each line, copy the description exactly as printed, with its original capitalization.
3. Assign the account code from the category using this procedure:
   - office_supplies (paper, toner, stationery) -> "6100"
   - travel (airfare, hotel, mileage) -> "6200"
   - software (license, subscription, saas) -> "6300"
   - utilities (electric, water, internet) -> "6400"
4. Write the amount as a plain number. Remove commas: `1,200` becomes `1200`.
5. Total = sum of all line amounts, rounded to 2 decimals.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change description capitalization.
- Do not keep thousands separators in numbers.
- Do not drop or reorder lines.

## Examples

### Example 1
Input:
Voucher VCH-1001, period 2026-03.
- Printer toner cartridges (office_supplies): 245.5
- Team license renewal (software): 1,200

Output:
{"document_no": "VCH-1001", "period": "2026-03", "lines": [{"description": "Printer toner cartridges", "account_code": "6100", "amount": 245.5}, {"description": "Team license renewal", "account_code": "6300", "amount": 1200}], "total": 1445.5}
