---
name: s0144
description: Write a JSON object with a subject and body for a confirmation e-mail of a completed online transaction and its shipment.
---

# Transaction and Shipment Confirmation E-mail (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object and nothing else. No markdown fences, no prose.

{"subject": "<subject line>", "body": "<e-mail body>"}

## Steps

1. Read the transaction input.
2. Copy the subject line exactly as given in the input.
3. Copy the body text exactly as given in the input.
4. Do not add fields, greetings, or sign-offs that are not in the input.
5. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not paraphrase the subject line or body text.
- Do not add extra keys beyond "subject" and "body".
- Do not change order ids, names, amounts, carriers, or tracking numbers.

## Examples

### Example 1
Input:
subject_line: Your order ORD-4821 has shipped
body_text: Thank you for your purchase.
Output:
{"subject": "Your order ORD-4821 has shipped", "body": "Thank you for your purchase."}
