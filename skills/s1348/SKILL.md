---
name: s1348
description: Turn a bicycle parts-order request into a structured order record with line totals and an order total.
---

# Order Bicycle Parts (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order: shop, supplier, order_date, order_total, lines. Each line has part_name, quantity, status, line_total. No markdown fences, no prose.

## Steps

1. Copy the shop name and supplier name exactly as written, with original capitalization.
2. Copy the order date as YYYY-MM-DD.
3. For each line item, copy part_name exactly. Quantity is a whole number.
4. Set status: `order` when the line says in stock or order; `backorder` when it says backorder or back-ordered; `discontinued` when it says discontinued or no longer stocked.
5. line_total = quantity * unit_price, rounded to 2 decimals.
6. order_total = sum of line_total for all lines, rounded to 2 decimals.
7. Keep every line in input order. Do not drop lines.

## Traps

- Do not wrap output in fences.
- Do not drop digits when reading prices with thousands separators (233,000 is 233000).
- Copy names with original capitalization; do not lowercase them.
- Do not invent fields.

## Example

Input: Shop Ridgeline Cycle Works orders from Harbor Supply Co on 2026-03-02. 2 x 700c rear wheel 32H at $45.50 (in stock). 5 x brake pad set road at $6.25 (backorder).

Output:
{"shop": "Ridgeline Cycle Works", "supplier": "Harbor Supply Co", "order_date": "2026-03-02", "order_total": 122.5, "lines": [{"part_name": "700c rear wheel 32H", "quantity": 2, "status": "order", "line_total": 91.0}, {"part_name": "brake pad set road", "quantity": 5, "status": "backorder", "line_total": 31.25}]}
