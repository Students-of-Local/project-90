---
name: s0144
description: Produce a JSON confirmation e-mail subject and key fields for a completed online transaction and shipment.
---

# Transaction and Shipment Confirmation E-mail (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys:

{"subject": "...", "order_id": "...", "customer_name": "...", "ship_date": "YYYY-MM-DD", "carrier": "...", "tracking_number": "...", "total": 0.0}

No markdown fences. No extra keys. No prose.

## Steps

1. Read the facts: order id, customer name, order total, ship date, carrier, tracking number, subject text.
2. Copy the subject text exactly into "subject".
3. Copy the order id exactly into "order_id".
4. Copy the customer name exactly into "customer_name".
5. Write the ship date as YYYY-MM-DD.
6. Copy the carrier and tracking number exactly.
7. Write the total as a plain number (no currency symbol).
8. Check that all seven keys are present and nothing else is.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys such as "body" or "notes".
- Do not change the spelling of names, ids or tracking numbers.
- Do not write the total with a currency symbol.

## Examples

### Example 1
Input facts: subject "Your order has shipped"; order ORD-1001, customer Alex Morgan, total 42.5; ship date 2026-03-14, carrier Northwind Express, tracking NW998877.
Output:
{"subject": "Your order has shipped", "order_id": "ORD-1001", "customer_name": "Alex Morgan", "ship_date": "2026-03-14", "carrier": "Northwind Express", "tracking_number": "NW998877", "total": 42.5}
