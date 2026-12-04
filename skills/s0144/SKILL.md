---
name: s0144
description: Write a structured e-mail confirmation of a completed online order and its shipment.
---

# Order Transaction and Shipment E-mail Confirmation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and no other text:

{"to": ..., "order_number": ..., "subject": ..., "body": ..., "total_charged": ..., "currency": ..., "carrier": ..., "tracking_number": ..., "estimated_delivery": ...}

- to: the customer e-mail address, copied exactly.
- order_number: the order number copied exactly (keep its prefix).
- subject: the subject line copied exactly from the input.
- body: the e-mail body copied exactly from the input.
- total_charged: the total as a plain number (no currency symbol, no thousands separators).
- currency: one of USD, EUR, GBP, CAD.
- carrier: the carrier name copied exactly.
- tracking_number: the tracking number copied exactly.
- estimated_delivery: ship date plus transit days, written as YYYY-MM-DD.

Do not wrap the output in markdown fences. Do not add fields.

## Steps

1. Read the input. Find the customer e-mail, order number, total and currency, carrier, tracking number, ship date, transit days, subject and body.
2. Copy every string character for character with its original capitalization. Keep the carrier and the subject exactly as written.
3. Remove thousands separators from the total: `1,284.50` becomes `1284.50`. Keep every digit. Each comma stands for three digits.
4. Compute estimated_delivery: add transit_days to ship_date (calendar days). Write the result as YYYY-MM-DD.
5. Check every field before answering.

## Traps (Do Not Do These)

- Do not change the capitalization of any copied string.
- Do not drop digits when removing commas from the total.
- Do not write the currency symbol in total_charged.
- Do not add the transit days incorrectly: count calendar days from the ship date.

## Examples

### Example 1
Input:
Customer: Mara Quillon <mara.quillon@example.org>. Order ORD-44091, total 1,284.50 USD, payment captured. Shipped 2026-03-10 via Harbor Freight Lines, tracking HF7720938811, transit 4 days. Subject: Your order ORD-44091 has shipped. Body: Thank you for your purchase. Your payment was captured and your order is on its way.
Output:
{"to": "mara.quillon@example.org", "order_number": "ORD-44091", "subject": "Your order ORD-44091 has shipped", "body": "Thank you for your purchase. Your payment was captured and your order is on its way.", "total_charged": 1284.50, "currency": "USD", "carrier": "Harbor Freight Lines", "tracking_number": "HF7720938811", "estimated_delivery": "2026-03-14"}
