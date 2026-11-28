---
name: invoice-extract
description: Extract messy receipts and invoices into strictly valid JSON with exact cent-level arithmetic verification on <=3B local models.
---

# Invoice & Receipt Extraction (Project 90, <= 3B Tier)

Extract structured data from one receipt or invoice into ONE raw JSON object.

## Hard Output Rules (CRITICAL)

- Output ONLY one raw JSON object starting with { and ending with }.
- NEVER use backticks, markdown fences, or prose before or after the JSON.
- Use these EXACT 9 top-level keys: vendor, invoice_number, date, currency, items, subtotal, tax, discount, total.
- Each object in items MUST have these EXACT 4 keys: description, qty, unit_price, line_total.

## Step-by-Step Rules

1. vendor: exact company or store name from the top of the receipt/invoice.
2. invoice_number: explicit invoice, receipt, check, order, statement, or work-order ID string (such as INV-4410, CHK-309, BK-88412). A date or time is NEVER an invoice_number. If no explicit ID is printed, use null.
3. date: convert to strict ISO format YYYY-MM-DD:
   - US dates MM/DD/YYYY -> YYYY-MM-DD (example: 03/14/2026 -> 2026-03-14).
   - UK/EU dates DD/MM/YYYY or DD.MM.YYYY (with GBP, EUR, VAT, London, Berlin, Germany) -> YYYY-MM-DD (example: 19/05/2026 -> 2026-05-19, 14.11.2026 -> 2026-11-14).
   - Named months (Apr 2, 2026 or November 3, 2026) -> 2026-04-02, 2026-11-03.
4. currency: 3-letter uppercase ISO code:
   - C$ or CAD or Canada -> CAD
   - £ or GBP -> GBP
   - € or EUR -> EUR
   - $ or USD -> USD
5. Numbers MUST be plain JSON numbers (no quotes, no currency symbols, no commas like 1,050.00 -> 1050.0).
6. Sign rule (CRITICAL):
   - discount MUST ALWAYS be a NON-NEGATIVE number >= 0, even when printed with a minus sign (example: Promo Discount: -$15.00 -> "discount": 15.0; Insurance Adjustment: -$30.00 -> "discount": 30.0). If no discount/credit/adjustment appears, use 0.0.
   - tax MUST ALWAYS be >= 0 (includes Sales Tax, VAT, GST, HST). If no tax appears, use 0.0.
7. Arithmetic verification before outputting:
   - Each item: qty * unit_price == line_total.
   - Sum of all item line_total values == subtotal.
   - subtotal + tax - discount == total.
   - total matches the final printed total due/paid.

## Examples (Notice: NO backticks, raw JSON only)

Example 1 Input:
NORTHSTAR TOOLS LLC
Invoice #: INV-4410 | Date: 03/14/2026
2 x Hex Bolt Pack @ $14.50 = $29.00
1 x Torque Wrench @ $38.00 = $38.00
Subtotal: $67.00
Sales Tax (8%): $5.36
TOTAL DUE: $72.36

Example 1 Output:
{"vendor": "NORTHSTAR TOOLS LLC", "invoice_number": "INV-4410", "date": "2026-03-14", "currency": "USD", "items": [{"description": "Hex Bolt Pack", "qty": 2, "unit_price": 14.5, "line_total": 29.0}, {"description": "Torque Wrench", "qty": 1, "unit_price": 38.0, "line_total": 38.0}], "subtotal": 67.0, "tax": 5.36, "discount": 0.0, "total": 72.36}

Example 2 Input:
CloudMetrics Inc.
Statement SUB-9021   Issued: Apr 2, 2026
- Pro Seat Monthly (qty 3, $25.00 ea) .... $75.00
Subtotal: $75.00
Promo Discount: -$15.00
Tax: $0.00
Amount Paid: $60.00 USD

Example 2 Output:
{"vendor": "CloudMetrics Inc.", "invoice_number": "SUB-9021", "date": "2026-04-02", "currency": "USD", "items": [{"description": "Pro Seat Monthly", "qty": 3, "unit_price": 25.0, "line_total": 75.0}], "subtotal": 75.0, "tax": 0.0, "discount": 15.0, "total": 60.0}
