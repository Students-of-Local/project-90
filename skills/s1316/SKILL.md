---
name: s1316
description: From an RV service work order, list the parts needed, estimate the parts cost with tax, and list the work steps in order.
---

# RV Service Parts, Cost and Work Plan (Project 90, <= 3B Tier)

## Input

The input is a service work order with:
- a vehicle model line,
- a sales tax rate line,
- a parts table (part name, part number, unit price, quantity, availability),
- a procedure notes section (ordered steps).

## Output Format

Return ONE JSON object and nothing else. No markdown fences. No prose.

{"vehicle": "<vehicle>", "parts_needed": [{"part_number": "<number>", "part_name": "<name>", "quantity": <int>, "line_total": <number>, "status": "in_stock" or "order_required"}], "parts_total": <number>, "work_steps": ["<step>", ...]}

## Steps

1. Copy the vehicle model exactly as written, keeping its capitalization.
2. For each parts table row, in the order listed, copy the part name and part number exactly (keep capitalization and dashes).
3. Set quantity to the number of units listed, as an integer.
4. Compute line_total = unit_price * quantity. Keep two decimals.
5. Set status to "in_stock" when the row says in stock or on hand. Set it to "order_required" when the row says special order, backordered or not stocked.
6. Compute parts_total = sum of all line_total values, then add tax: parts_total = subtotal * (1 + tax_rate_percent / 100). Round to two decimals.
7. Copy each procedure step exactly, in the order given, into work_steps.

## Number Rules

- Remove dollar signs and thousands separators, keeping every digit: `1,240.00` becomes `1240.00`.
- The tax rate is a percent: 7.5 means multiply by 1.075.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop any parts row, even if it is on order.
- Do not change the order of steps or parts.
- Do not convert the part number case or remove dashes.
- Do not forget tax when computing parts_total.

## Example

Input:
Vehicle: Harbor Vista 27F
Sales tax: 7.5%
Parts:
- Water pump assembly, WP-220-C, $84.50, qty 1, in stock
- Gasket kit, GK-17, $12.25, qty 2, special order
Procedure:
1. Drain coolant
2. Replace water pump
3. Refill and bleed system

Output:
{"vehicle": "Harbor Vista 27F", "parts_needed": [{"part_number": "WP-220-C", "part_name": "Water pump assembly", "quantity": 1, "line_total": 84.5, "status": "in_stock"}, {"part_number": "GK-17", "part_name": "Gasket kit", "quantity": 2, "line_total": 24.5, "status": "order_required"}], "parts_total": 117.61, "work_steps": ["Drain coolant", "Replace water pump", "Refill and bleed system"]}
