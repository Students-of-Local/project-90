---
name: s1059
description: Calculate the check amount for a utility, tax or other payment from a payables packet and return the check record as JSON.
---

# Calculate and Prepare Checks for Utilities, Taxes and Other Payments (Project 90)

## Output Format

Return ONE JSON object with exactly these keys, in this order, and nothing else:

{"payee": "...", "payment_kind": "utility|tax|other", "check_amount": 0.00, "due_date": "YYYY-MM-DD", "memo": "..."}

No markdown fences. No prose.

## Steps

1. Copy the payee name exactly, keeping its original capitalization (for example `Harbor Supply Co`).
2. Set payment_kind from the packet: utility, tax, or other.
3. Read the base amount (pre-tax invoiced amount) and the tax rate percent (0 if none).
4. Read the late fee (0 if none).
5. Compute check_amount = base * (1 + tax_rate_percent / 100) + late_fee. Round to 2 decimals. Write it as a number, not a string.
6. Copy due_date exactly as YYYY-MM-DD.
7. Copy the invoice or account reference exactly into memo.

## Traps (Do Not Do These)

- Do not write check_amount as a string.
- Do not drop the late fee or the tax.
- Do not change the capitalization of the payee.
- Do not add keys that are not listed.

## Examples

### Example 1
Input: Harbor Supply Co invoice INV-20417, base 1240.50, no tax, no late fee, due 2026-03-14.
Output:
{"payee": "Harbor Supply Co", "payment_kind": "other", "check_amount": 1240.5, "due_date": "2026-03-14", "memo": "INV-20417"}

### Example 2
Input: Northgate Power utility account ACCT-88213, base 233.10, tax 6.5 percent, late fee 10, due 2026-02-28.
Output:
{"payee": "Northgate Power", "payment_kind": "utility", "check_amount": 258.22, "due_date": "2026-02-28", "memo": "ACCT-88213"}
