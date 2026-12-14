---
name: sales-tax-nexus-check
description: Copy seven labeled values from a seller brief into one flat JSON card; a deterministic renderer applies the pinned state sales-tax thresholds and rates, flags physical and economic nexus, and computes the estimated state tax and order total.
---

# Sales Tax Nexus Card (Project 90, <= 3B tier)

You do not calculate anything. Read ONE seller brief and output ONE raw JSON object with
these EXACT 7 keys: seller_id, state, trailing_12m_sales, trailing_12m_transactions,
order_subtotal, has_physical_presence, buyer_exempt. A deterministic renderer owns every
threshold, every rate, every nexus rule, every percentage, and every dollar amount. You only
copy values.

## Output format

- Output only one raw JSON object: opening brace, the 7 keys, closing brace.
- No markdown fences, no backticks, no comments, no sentences before or after.
- Every money value is a plain JSON number: no dollar sign, no commas, no quotes.
- Every boolean is true or false, never a string.
- buyer_exempt is false when the brief has no Buyer exempt line.

## Copy each field

- seller_id: the reference after the Seller ID line, copied exactly, dashes and letters
  unchanged. Copy SLR-26-0147, never a company name.
- state: copy the State line exactly. Keep CA as CA and keep California as California.
  Never translate one form into the other. Never guess a state the brief does not state.
- trailing_12m_sales: the amount after Trailing 12-month sales.
- trailing_12m_transactions: the whole count after Trailing 12-month transactions.
- order_subtotal: the amount after Order subtotal.
- has_physical_presence: true when the Physical presence line says yes or true; false when
  it says no or false.
- buyer_exempt: true when the Buyer exempt line says yes or true; false when it says no or
  false. Write false when the line is absent.

Strip the dollar sign and thousands commas from every amount. A blank line, letterhead,
greeting, or footer is not a value. Never use today's date. Never invent a missing amount.

## Example (placeholder values only)

Brief says:
Seller ID: SLR-0000
State: CA
Trailing 12-month sales: $111,111.11
Trailing 12-month transactions: 1,234
Order subtotal: $222.22
Physical presence: no
Buyer exempt: no

Card:
{"seller_id": "SLR-0000", "state": "CA", "trailing_12m_sales": 111111.11, "trailing_12m_transactions": 1234, "order_subtotal": 222.22, "has_physical_presence": false, "buyer_exempt": false}

## Traps (Do Not Do These)

- Do not add state_code, no_sales_tax_state, physical_nexus, economic_nexus, has_nexus,
  nexus_basis, sales_threshold_usd, sales_pct_of_threshold, state_base_rate_pct,
  taxable_amount, estimated_state_tax, or order_total. The renderer adds them.
- Do not compute a threshold, a percentage, a tax, or an order total.
- Do not write yes, no, 1, or 0 for a boolean. Write true or false.
- Do not put dollar signs or commas inside a number, and do not quote a number.
- Do not rename, drop, or reorder keys. Do not wrap the card in fences or prose.
- Do not copy the company name, address, or letterhead into seller_id.
- Do not change a seller_id's letters, digits, or dashes.
- Do not treat a missing Buyer exempt line as an error; write false.
- Do not choose a state or an exemption the brief does not state.

## Resume

If a retry is requested, read the FIX lines and change ONLY the field each FIX names; resend
the same single JSON object with all 7 keys.
