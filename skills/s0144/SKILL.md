---
name: s0144
description: Produce a structured e-mail confirmation for a completed merchant transaction and its shipment.
---

# E-mail Confirmation of Completed Transaction and Shipment (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys and no other text, no markdown fences:

{"to": "<customer e-mail>", "subject": "<subject>", "transaction_summary": "<summary>", "shipment_summary": "<summary>"}

## Steps

1. Read the order record. Find the customer e-mail, the transaction status, and the shipment fields.
2. Set "to" to the customer e-mail, copied character for character with its original capitalization.
3. Set "transaction_summary":
   - "Payment completed" if the status is completed, paid, or settled.
   - "Payment pending" if the status is pending or awaiting.
   - "Payment failed" if the status is failed or declined.
4. Set "shipment_summary":
   - "Shipped" if the record includes a carrier, a tracking number, and a ship date.
   - "Not yet shipped" otherwise.
5. Set "subject":
   - "Your order has shipped" if shipment_summary is "Shipped".
   - "Order confirmation" otherwise.
6. Copy the e-mail address exactly. Do not change its capitalization.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not invent a tracking number, carrier, or date.
- Do not change the customer e-mail's capitalization.
- Do not add any key that is not listed above.

## Examples

### Example 1
Input: Order ORD-48213 for Dana Whitfield, dana.w@example.com. Status: completed. Shipped via Harbor Freight Post, tracking HF7741920, shipped 2026-03-02.
Output:
{"to": "dana.w@example.com", "subject": "Your order has shipped", "transaction_summary": "Payment completed", "shipment_summary": "Shipped"}

### Example 2
Input: Order ORD-50177 for Tom Reyes, Tom.Reyes@Mail.Example. Status: pending. Not yet shipped.
Output:
{"to": "Tom.Reyes@Mail.Example", "subject": "Order confirmation", "transaction_summary": "Payment pending", "shipment_summary": "Not yet shipped"}
