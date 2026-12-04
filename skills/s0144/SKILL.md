---
name: s0144
description: Produce the structured fields of an e-mail confirming a completed online transaction and its shipment.
---

# Transaction and Shipment Confirmation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys and no markdown fences or prose:

{"order_number": "...", "customer_email": "...", "confirmation_date": "YYYY-MM-DD", "payment_status": "paid|partially_paid|unpaid", "shipment": {"carrier": "...", "tracking_number": "...", "ship_date": "YYYY-MM-DD", "estimated_delivery": "YYYY-MM-DD"}, "items": [{"name": "...", "quantity": 0, "line_total": 0.0}], "order_total": 0.0, "currency": "USD|EUR|GBP"}

## Steps

1. Read the order record. Copy order_number, customer_email, carrier, tracking_number and item names character for character, keeping original capitalization.
2. payment_status: "paid" if the record says paid in full or payment captured or payment received; "partially_paid" if it says partial payment; "unpaid" if it says payment pending or unpaid.
3. confirmation_date is the ship_date of the shipment, in YYYY-MM-DD form.
4. For each item, line_total = quantity multiplied by unit_price. Write it with two decimals and keep every digit.
5. order_total is the order total stated in the record. currency is the code stated in the record.
6. Dates stay in YYYY-MM-DD form. Do not remove digits from numbers.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names, carriers or tracking numbers.
- Do not drop any item from the list.
- A "partial payment" is partially_paid, not paid.

## Examples

### Example 1
Input: Order ORD-40517 for Marisol Penhallow (m.penhallow@example.com), placed 2026-02-03, paid in full. Shipped 2026-02-05 via Northwind Express, tracking NX7741902, estimated delivery 2026-02-09. Items: Trail Kettle 1L x2 at 24.50; Insulated Mug x1 at 13.00. Total 62.00 USD.
Output: {"order_number": "ORD-40517", "customer_email": "m.penhallow@example.com", "confirmation_date": "2026-02-05", "payment_status": "paid", "shipment": {"carrier": "Northwind Express", "tracking_number": "NX7741902", "ship_date": "2026-02-05", "estimated_delivery": "2026-02-09"}, "items": [{"name": "Trail Kettle 1L", "quantity": 2, "line_total": 49.00}, {"name": "Insulated Mug", "quantity": 1, "line_total": 13.00}], "order_total": 62.00, "currency": "USD"}
