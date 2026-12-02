---
name: s1184
description: Prepare a correspondence record (damage claim, credit or billing inquiry, invoice, or service complaint) from an account file.
---

# Correspondence Record (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order, no fences, no prose:

{"document_type": ..., "customer": ..., "reference_number": ..., "amount_due": ..., "amount_disputed": ..., "action_date": ..., "priority": ...}

## Steps

1. Find the document kind in the file. Use the enum that matches the file's words: damage_claim, credit_inquiry, billing_inquiry, invoice, or service_complaint.
2. Copy the customer name exactly, with its original capitalization. Example: `Harbor Supply Co`.
3. Copy the reference number exactly as written.
4. amount_due = invoiced total minus paid total. Write a plain number with two decimals.
5. amount_disputed = the disputed amount stated in the file. Write a plain number.
6. action_date = the event date, written YYYY-MM-DD.
7. priority = urgent if the file says urgent or expedite; otherwise routine.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the list above.
- Remove thousands separators but keep every digit: `1,250.00` becomes `1250.00`.
- Do not change the customer name's capitalization.

## Examples

### Example 1
Input: Billing inquiry for Harbor Supply Co, ref HS-4471. Invoiced 1,250.00, paid 1,000.00, disputed 250.00, event 2026-02-10, routine.
Output: {"document_type": "billing_inquiry", "customer": "Harbor Supply Co", "reference_number": "HS-4471", "amount_due": 250.00, "amount_disputed": 250.00, "action_date": "2026-02-10", "priority": "routine"}
