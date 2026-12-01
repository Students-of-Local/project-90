---
name: interest-fee-charges
description: Extract account terms (principal, interest or rate and months, fees, service charge, discount, equity) so render.py can compute the interest charge and balance due.
---

# Interest, Fees and Balances

You do NOT do any arithmetic. You only copy values from the input into a JSON object.
A script (render.py) computes interest and balance_due afterwards.

## Output Format

Return ONLY one JSON object (no prose, no fences). Amounts are strings copied exactly from the input.

Keys:
- "principal": the principal amount
- "fees": the fees amount (if several fees are listed, give a JSON list of strings)
- "service_charge": the service charge (also called "service")
- "discount": the discount, positive number
- "equity": the equity amount
- Interest, ONE of these two ways:
  - If the input states an interest amount ("interest = 4.12"): "interest_charge": "4.12". Do not include rate or months.
  - Otherwise (the input has annual_rate_percent and months_outstanding): "annual_rate_percent": "22.14" and "months_outstanding": 4. Do not include interest_charge.

Ignore other fields such as account_holder or sample/case numbers.

## Steps

1. Find principal, fees, service charge, discount, equity in the input; copy each exactly (keep trailing zeros, e.g. 199.90).
2. Check whether the input gives an interest amount directly. If yes, copy it into interest_charge.
3. If not, copy annual rate percent and months outstanding.
4. Output the JSON object. Never compute interest_charge from a rate yourself and never output balance_due.

## Example 1 (interest stated)

Input: Sample 7 case 0: principal=198.57, interest=4.12, fees=44.83, service=32.46, discount=199.90, equity=72.03
Output:
{"principal": "198.57", "interest_charge": "4.12", "fees": "44.83", "service_charge": "32.46", "discount": "199.90", "equity": "72.03"}

## Example 2 (rate and months)

Input: {"account_holder": "Birch Traders", "principal": "7265.90", "annual_rate_percent": "22.14", "months_outstanding": 4, "fees": "39.23", "service_charge": "13.20", "discount": "3.97", "equity": "3.79"}
Output:
{"principal": "7265.90", "annual_rate_percent": "22.14", "months_outstanding": 4, "fees": "39.23", "service_charge": "13.20", "discount": "3.97", "equity": "3.79"}

## If render.py reports a FIX line

Correct the named field in your JSON and answer again with the JSON object only.
