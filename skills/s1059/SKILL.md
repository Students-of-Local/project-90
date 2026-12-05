---
name: s1059
description: Compute the amount of each utility, tax or vendor payment and output the check record (payee, amount, memo, due date).
---

# Prepare Check for Utility, Tax or Vendor Payment (Project 90, <= 3B Tier)

## Output Format

Output exactly one JSON object with keys payee, amount, memo, due_date. No fences, no prose.

## Steps

1. Copy the payee name exactly, with its original capitalization (example: Harbor Supply Co).
2. Compute usage charge = usage_units * rate_per_unit.
3. Subtotal = usage charge + fixed_charge.
4. Tax = subtotal * tax_rate_percent / 100.
5. amount = subtotal + tax, rounded to 2 decimals.
6. Copy the memo label exactly.
7. Copy due_date exactly as YYYY-MM-DD.

## Traps

- Do not drop digits when reading numbers. 1,240 is 1240.
- Do not change the payee or memo capitalization.
- Percent is divided by 100 once.

## Example

Input: Harbor Supply Co, 1240 units at 0.85, fixed 12.5, tax 6.0%, due 2026-03-14, memo Acct 4471 water.
Subtotal = 1054 + 12.5 = 1066.5. Tax = 63.99. Amount = 1130.49.
Output: {"payee": "Harbor Supply Co", "amount": 1130.49, "memo": "Acct 4471 water", "due_date": "2026-03-14"}
