---
name: itemized-invoice
description: Build an itemized invoice JSON with line totals, subtotal, discount, tax and amount due from a list of services or items.
---

# Itemized Invoice (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object. No markdown fences, no prose.

{"invoice_no": "<string>", "seller": "<string>", "customer": "<string>", "lines": [{"description": "<string>", "quantity": <number>, "unit_price": <number>, "line_total": <number>}], "subtotal": <number>, "discount": <number>, "tax": <number>, "amount_due": <number>}

All money values are numbers with exactly 2 decimal places (for example 120.00), not strings.

## Steps

1. Copy invoice_no, seller and customer from the input. If one is missing, use "UNKNOWN".
2. For each service or item, in input order, create one line.
3. line_total = quantity * unit_price, rounded to 2 decimals (half up).
4. subtotal = sum of all line_total values.
5. discount = the discount amount stated in the input (0.00 if none). If the input gives a percent, discount = subtotal * percent / 100, rounded to 2 decimals.
6. taxable = subtotal - discount. tax = taxable * tax_rate / 100, rounded to 2 decimals (0.00 if no rate).
7. amount_due = taxable + tax, rounded to 2 decimals.
8. Check: subtotal, discount, tax and amount_due all have 2 decimals; lines match input count.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add lines that are not in the input.
- Do not write money as strings like "$120".
- Do not apply tax before discount.
- Do not use quantity 0 unless the input says so.

## Examples

### Example 1
Input: Invoice INV-100 from Harbor Print to Lee Co. 3 posters at 12.50 each, 1 banner at 40.00. Tax 10%. No discount.
Output:
{"invoice_no": "INV-100", "seller": "Harbor Print", "customer": "Lee Co.", "lines": [{"description": "posters", "quantity": 3, "unit_price": 12.50, "line_total": 37.50}, {"description": "banner", "quantity": 1, "unit_price": 40.00, "line_total": 40.00}], "subtotal": 77.50, "discount": 0.00, "tax": 7.75, "amount_due": 85.25}

### Example 2
Input: Invoice INV-7 from Oak Repairs to Mira Ruiz. 2 hours labor at 60.00. Parts: 1 pump at 30.00. Discount 10%. Tax 5%.
Output:
{"invoice_no": "INV-7", "seller": "Oak Repairs", "customer": "Mira Ruiz", "lines": [{"description": "labor", "quantity": 2, "unit_price": 60.00, "line_total": 120.00}, {"description": "pump", "quantity": 1, "unit_price": 30.00, "line_total": 30.00}], "subtotal": 150.00, "discount": 15.00, "tax": 6.75, "amount_due": 141.75}
