---
name: itemized-invoice
description: Copy invoice header fields and the raw items text; a script parses items and computes totals, discount, tax and amount due.
---

# Itemized Invoice

You only COPY text from the input. Do NOT calculate or interpret anything. A script parses the items, the discount and the tax, and does all arithmetic.

## Output Format

Return ONLY one JSON object. No markdown fences, no prose.

{"invoice_no": "<string>", "seller": "<string>", "customer": "<string>", "items_text": "<string>"}

## Steps

1. invoice_no: copy exactly the text after "Invoice no:".
2. seller: copy exactly the text after "Seller:" (up to the period that ends it).
3. customer: copy exactly the text after "Customer:".
4. items_text: copy EXACTLY everything after "Items:" to the end of the input, character for character. Keep every item, every quantity (decimals like 3.75 stay 3.75), every price, and the trailing discount / tax words (e.g. ", 5% tax" or ", 10% discount, 5% tax"). Do not shorten, reorder, round or drop anything. Do not include the word "Items:" itself.
5. Never add other keys. Never write numbers you computed.

## Example 1

Input: Seller: Oak Repairs. Customer: Mira Ruiz. Invoice no: INV-7. Items: Labor x2 at 60.00; Pump x1 at 30.00, 10% discount, 5% tax.
Output:
{"invoice_no": "INV-7", "seller": "Oak Repairs", "customer": "Mira Ruiz", "items_text": "Labor x2 at 60.00; Pump x1 at 30.00, 10% discount, 5% tax."}

## Example 2 (one item, tax only)

Input: Seller: Fir Co. Customer: Ana Lee. Invoice no: INV-9. Items: Survey x3.75 at 12.50, 7% tax.
Output:
{"invoice_no": "INV-9", "seller": "Fir Co.", "customer": "Ana Lee", "items_text": "Survey x3.75 at 12.50, 7% tax."}

If the script replies with a FIX: line, fix that in your JSON and answer again.
