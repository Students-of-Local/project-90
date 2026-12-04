---
name: s0144
description: Write the e-mail confirmation of a completed transaction and shipment from an order record, as one JSON object.
---

# Order Shipment E-mail Confirmation (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order, and nothing else (no fences, no prose):

{"subject": "Your order has shipped", "greeting": "<customer name>", "order_number": "<order number>", "payment_status": "paid|pending|refunded", "order_total": <number>, "carrier": "<carrier>", "tracking_number": "<tracking number>", "ship_date": "YYYY-MM-DD", "items": [{"name": "<item name>", "quantity": <integer>}]}

## Steps

1. Find the order number, customer name, payment status, order total and currency, carrier, tracking number, ship date, and every line item in the record.
2. Copy the order number, customer name, carrier, tracking number and item names character for character, keeping original capitalization and punctuation. Do not change case, do not add or drop prefixes.
3. payment_status: `paid` when the record says paid in full, payment captured or payment received; `pending` when it says payment pending or awaiting payment; `refunded` when it says refunded or refund issued. Use exactly these words.
4. order_total: the number only. Remove the currency symbol or code and every thousands comma. Keep every digit: `1,234.50` becomes `1234.50`. Count the digit groups: each comma stands for three more digits.
5. ship_date: copy the date in YYYY-MM-DD form.
6. items: keep every line item in the order it appears in the record. quantity is a whole number.
7. subject is always the text `Your order has shipped`.

## Traps (Do Not Do These)

- Do not wrap the JSON in ``` fences or add any text before or after it.
- Do not drop a line item, and do not merge two items.
- Do not write the currency inside order_total.
- Do not write `paid` when the record says pending, and do not invent a status word.
- Do not change the capitalization of a name, carrier or item (`Harbor Supply Co` stays `Harbor Supply Co`).
- Do not drop digits when removing commas: `233,000` is `233000`.

## Examples

### Example 1
Input record:
Order QX-20931 for Maren Hollis. Payment captured in full: total 84.50 USD. Shipped 2026-03-11 via Northwind Freight, tracking NW998127340. Items: Ceramic pour-over set x1; Paper filters (100 ct) x2.
Output:
{"subject": "Your order has shipped", "greeting": "Maren Hollis", "order_number": "QX-20931", "payment_status": "paid", "order_total": 84.5, "carrier": "Northwind Freight", "tracking_number": "NW998127340", "ship_date": "2026-03-11", "items": [{"name": "Ceramic pour-over set", "quantity": 1}, {"name": "Paper filters (100 ct)", "quantity": 2}]}

### Example 2
Input record:
Order HB-1044 for Tobias Renn. Payment pending; amount due 1,236.00 GBP. Dispatched 2026-04-02 by Harbor Supply Co, tracking HS40017722. Items: Industrial shelf bracket x12.
Output:
{"subject": "Your order has shipped", "greeting": "Tobias Renn", "order_number": "HB-1044", "payment_status": "pending", "order_total": 1236, "carrier": "Harbor Supply Co", "tracking_number": "HS40017722", "ship_date": "2026-04-02", "items": [{"name": "Industrial shelf bracket", "quantity": 12}]}
