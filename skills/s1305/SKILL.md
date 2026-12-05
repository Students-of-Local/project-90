---
name: s1305
description: Produce a carpentry cost estimate (materials, labor, markup, tax, total) from a job description.
---

# Carpentry Cost Estimate (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:
{"client": "...", "materials_subtotal": 0.0, "labor_subtotal": 0.0, "markup_amount": 0.0, "tax_amount": 0.0, "total": 0.0}

## Steps

1. Copy the client name exactly, keeping its original capitalization (e.g. `Harbor Supply Co`).
2. materials_subtotal = sum of (quantity x unit_price) over every material line.
3. labor_subtotal = labor_hours x labor_rate.
4. markup_amount = (materials_subtotal + labor_subtotal) x markup_percent / 100.
5. tax_amount = materials_subtotal x tax_percent / 100. Tax applies to materials only.
6. total = materials_subtotal + labor_subtotal + markup_amount + tax_amount.
7. Round every money value to 2 decimals.

## Traps (Do Not Do These)

- Do not apply tax to labor.
- Do not treat a percent like 10% as 10 when computing; divide by 100.
- Do not change the client name's capitalization.
- When a number has thousands separators, keep every digit (233,000 becomes 233000).

## Examples

### Example 1
Input: Client Harbor Supply Co. Materials: 12 at 18.50, 4 at 42.00. Labor 16 hours at 55/hour. Markup 10%. Sales tax 6% on materials.
Output:
{"client": "Harbor Supply Co", "materials_subtotal": 390.0, "labor_subtotal": 880.0, "markup_amount": 127.0, "tax_amount": 23.4, "total": 1420.4}
