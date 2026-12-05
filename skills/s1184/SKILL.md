---
name: s1184
description: Prepare a correspondence document (damage claim, credit or billing inquiry, invoice, or service complaint) from a customer account packet.
---

# Correspondence Document Preparation (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, no fences, no prose:

{"document_type": ..., "reference_number": ..., "recipient": ..., "amount_due": ..., "invoice_date": ..., "response_due_date": ..., "subject": ...}

## Steps

1. Find the reference number exactly as printed. Copy it character for character with its original capitalization.
2. Copy the customer name exactly as printed, including every word and its capitalization.
3. Choose document_type from the phrase the packet uses (damage claim, credit inquiry, billing inquiry, invoice, service complaint).
4. Choose subject from the reason stated in the packet.
5. Read amount billed and amount paid. amount_due = amount billed minus amount paid, as a plain number. Remove commas from numbers (233,000 becomes 233000). Keep every digit.
6. Read the invoice date (YYYY-MM-DD). response_due_date = invoice date plus response window days, written YYYY-MM-DD.
7. Check every field against the packet before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names or references.
- Do not drop digits when removing commas.
- Do not add keys not listed above.

## Examples

### Example 1
Input: Damage claim for Harbor Supply Co, reference INV-40718. Billed $1,240.50, paid $1,240.50. Invoice dated 2026-02-03; response within 14 days. Goods arrived damaged.
Output: {"document_type": "damage_claim", "reference_number": "INV-40718", "recipient": "Harbor Supply Co", "amount_due": 0, "invoice_date": "2026-02-03", "response_due_date": "2026-02-17", "subject": "damaged_goods"}

### Example 2
Input: Billing inquiry from Quillon Depot, reference BI-90231. Billed 233,000, paid 200,000. Invoice dated 2026-03-01; response within 30 days. Customer was charged twice.
Output: {"document_type": "billing_inquiry", "reference_number": "BI-90231", "recipient": "Quillon Depot", "amount_due": 33000, "invoice_date": "2026-03-01", "response_due_date": "2026-03-31", "subject": "duplicate_charge"}
