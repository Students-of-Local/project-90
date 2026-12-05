---
name: s1184
description: Prepare a correspondence record (damage claim, credit or billing inquiry, invoice, service complaint) from an account packet, with disputed amount including tax and the payment due date.
---

# Correspondence Record Preparation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"customer_name": "...", "account": "...", "document_kind": "...", "reference": "...", "disputed_with_tax": 0.0, "due_date": "YYYY-MM-DD"}

## Steps

1. Find the customer name and account code in the packet. Copy them character for character, keeping the original capitalization.
2. Identify the document kind from its cue phrase: `damage claim`, `credit inquiry`, `billing inquiry`, `invoice`, or `service complaint`. Use the matching snake_case value.
3. Copy the document reference number exactly as printed.
4. Read the disputed amount and the sales tax rate. Remove thousands separators: `1,240.50` becomes `1240.5`, and `233,000` becomes `233000` (keep every digit).
5. Compute disputed_with_tax = disputed_amount * (1 + tax_rate / 100). Round to 2 decimal places.
6. Read the issue date (YYYY-MM-DD) and the payment terms in days. Add the terms to the issue date to get due_date, in YYYY-MM-DD form.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of the customer name or account.
- Do not use the billed total in place of the disputed amount.
- The tax rate is a percent: 8.25% means divide by 100 before adding it.

## Examples

### Example 1
Input packet: Account AC-20417 for Harbor Supply Co. Damage claim DC-77120, issued 2026-03-02, payment terms 30 days. Disputed amount 310.25 dollars, sales tax 8.25%.
Output:
{"customer_name": "Harbor Supply Co", "account": "AC-20417", "document_kind": "damage_claim", "reference": "DC-77120", "disputed_with_tax": 335.84, "due_date": "2026-04-01"}
