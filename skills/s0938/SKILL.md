---
name: s0938
description: Turn one funeral-home account note into a structured account record with subtotal, tax and total.
---

# Funeral Home Account Record (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object, no code fences, no prose, with these keys in this order:

{"reference": "...", "counterparty": "...", "item": "...", "quantity": 0, "unit_price": 0.00, "subtotal": 0.00, "tax_rate_percent": 0.00, "tax": 0.00, "total": 0.00}

## Steps

1. Copy reference, counterparty and item exactly as written in the note.
2. Copy quantity as a whole integer.
3. Copy unit_price as the number written, in dollars.
4. Copy tax_rate_percent as the percent number written (6% becomes 6.0).
5. subtotal = quantity x unit_price, rounded to 2 decimals.
6. tax = subtotal x tax_rate_percent / 100, rounded to 2 decimals.
7. total = subtotal + tax, rounded to 2 decimals.
8. Output the JSON object only.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the skeleton.
- Do not write the tax rate as a fraction (0.06); write 6.0.
- Do not write numbers as strings; numbers are bare JSON numbers.

## Examples

### Example 1
Input:
Note INV-0412 from Harlow Supply Co.: 3 units of oak casket liner at $41.50 each, tax rate 6%.
Output:
{"reference": "INV-0412", "counterparty": "Harlow Supply Co.", "item": "oak casket liner", "quantity": 3, "unit_price": 41.5, "subtotal": 124.5, "tax_rate_percent": 6.0, "tax": 7.47, "total": 131.97}

### Example 2
Input:
Note LD-7720 from Brenner Floral: 1 unit of standing spray at $129.99 each, tax rate 8.25%.
Output:
{"reference": "LD-7720", "counterparty": "Brenner Floral", "item": "standing spray", "quantity": 1, "unit_price": 129.99, "subtotal": 129.99, "tax_rate_percent": 8.25, "tax": 10.72, "total": 140.71}
