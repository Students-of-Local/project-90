---
name: s1059
description: Calculate the amount due for a utility, tax or vendor payment and prepare the check record.
---

# Calculate and prepare check for a payment (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with these keys, in this order:
payee, payment_category, invoice_number, base_amount, discount_amount, late_fee, amount_due, check_date

No markdown fences. No prose.

## Steps

1. Copy `payee` and `invoice_number` exactly as written, keeping original capitalization and punctuation.
2. Set `payment_category` to one enum value: `utility`, `tax`, or `vendor`. Use the cue words in the packet.
3. Read `base_amount`. Remove thousands separators (`1,250.00` becomes `1250.00`). Keep every digit.
4. Read `discount_rate_percent`, `late_fee_percent`, `days_late`. A percent like `2%` means 2.0.
5. `discount_amount` = base_amount * discount_rate_percent / 100, rounded to 2 decimals. Zero if no discount.
6. `late_fee` = base_amount * late_fee_percent / 100, rounded to 2 decimals, only if days_late > 0. Otherwise 0.0.
7. `amount_due` = base_amount - discount_amount + late_fee, rounded to 2 decimals.
8. Copy `check_date` as YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not drop digits when removing commas: `233,000` is `233000`.
- Do not apply the discount when days_late > 0 (the discount window has passed).
- Do not add the late fee when days_late is 0.
- Do not lowercase or retitle `payee` or `invoice_number`.
- Numbers are JSON numbers, not strings.

## Examples

### Example 1
Input: Harbor Supply Co invoice INV-44102, gross 1,250.00, 2% early discount, paid on time, check date 2026-03-10.
Output:
{"payee": "Harbor Supply Co", "payment_category": "vendor", "invoice_number": "INV-44102", "base_amount": 1250.0, "discount_amount": 25.0, "late_fee": 0.0, "amount_due": 1225.0, "check_date": "2026-03-10"}

### Example 2
Input: Quillon Water Authority bill WA-7731, 88.40, 5% late fee, 12 days late, check date 2026-02-03.
Output:
{"payee": "Quillon Water Authority", "payment_category": "utility", "invoice_number": "WA-7731", "base_amount": 88.4, "discount_amount": 0.0, "late_fee": 4.42, "amount_due": 92.82, "check_date": "2026-02-03"}
