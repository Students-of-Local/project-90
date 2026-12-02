---
name: s1084
description: Compose a customer statement/letter about a discrepancy and outstanding unpaid items, returning structured JSON.
---

# Customer Statement Correspondence (s1084)

## Output Format

Return ONE JSON object, no markdown fences, no prose:

{"addressee": "...", "account_number": "...", "statement_date": "YYYY-MM-DD", "discrepancy_kind": "overcharge|undercharge|duplicate_payment|none", "discrepancy_amount": 0.0, "outstanding_total": 0.0, "outstanding_items": [{"reference": "...", "amount": 0.0}]}

## Steps

1. Copy the customer name exactly, with original capitalization, as addressee.
2. Copy the account number exactly.
3. Copy the statement date exactly as YYYY-MM-DD.
4. Choose discrepancy_kind from the record's wording: "billed more" or "overcharged" means overcharge; "billed less" or "undercharged" means undercharge; "paid twice" or "duplicate payment" means duplicate_payment; "no discrepancy" means none.
5. Copy the discrepancy amount as a number. Remove commas: 1,250.00 becomes 1250.00.
6. List every outstanding item in input order, copying reference and amount as numbers.
7. outstanding_total is the sum of all outstanding item amounts, rounded to 2 decimals.

## Traps

- Do not wrap output in ``` fences.
- Do not drop digits when removing thousands separators: each comma stands for three digits.
- Do not add fields not listed in Output Format.

## Examples

Input: Customer Harbor Supply Co, 12 Dock Road, Erie PA 16501. Account AC-5521, statement 2026-01-15. Record shows Harbor Supply Co was billed more than owed by 88.40. Outstanding: INV-40 for 310.00 and INV-41 for 95.10.
Output: {"addressee": "Harbor Supply Co", "account_number": "AC-5521", "statement_date": "2026-01-15", "discrepancy_kind": "overcharge", "discrepancy_amount": 88.4, "outstanding_total": 405.1, "outstanding_items": [{"reference": "INV-40", "amount": 310.0}, {"reference": "INV-41", "amount": 95.1}]}
