---
name: s0144
description: Write a JSON e-mail confirming a completed transaction and its shipment, from a transaction record.
---

# Transaction and Shipment Confirmation E-mail (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, no fences, no prose:

{"to": "<customer e-mail>", "subject": "<subject line>", "body": "<e-mail body>"}

## Steps

1. Copy the customer e-mail exactly into "to".
2. Subject must be: Order <order id> confirmed and shipped
3. Body must contain, in this order, on separate lines:
   a. Greeting: Dear <customer name>,
   b. Sentence: Your order <order id> has been completed.
   c. One line per item: <quantity> x <item name>
   d. Sentence: Order total: <total exactly as given>.
   e. Sentence: Your order has shipped with <carrier>. Tracking number: <tracking number>.
   f. Closing: Thank you for your purchase.
4. Copy every number, identifier and name exactly as written in the input. Do not round, reformat or translate them.
5. Do not add any fact not in the input.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond to, subject, body.
- Do not change the order id, tracking number or total.
- Do not omit any item line.

## Examples

### Example 1
Input:
order_id: ORD-4471, customer: Ana Lim, email: ana.lim@example.com, items: 2 x Desk Lamp; 1 x Cable Set, total: 58.90 USD, carrier: Northwind Post, tracking: NW998812
Output:
{"to": "ana.lim@example.com", "subject": "Order ORD-4471 confirmed and shipped", "body": "Dear Ana Lim,\nYour order ORD-4471 has been completed.\n2 x Desk Lamp\n1 x Cable Set\nOrder total: 58.90 USD.\nYour order has shipped with Northwind Post. Tracking number: NW998812.\nThank you for your purchase."}
