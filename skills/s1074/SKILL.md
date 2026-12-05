---
name: s1074
description: Complete an inventory transfer form from an in-house stock movement record.
---

# Inventory Transfer Form (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"transfer_no": "...", "date": "YYYY-MM-DD", "from_location": "...", "to_location": "...", "item_code": "...", "item_name": "...", "quantity": 0, "unit_value": 0.0, "unit": "...", "transfer_total": 0.0}

No markdown fences. No prose.

## Steps

1. Read the movement record. Find the transfer number, date, source location, destination location, item code, item name, quantity, unit value and unit.
2. Copy the transfer number, locations, item code, item name and unit exactly as written, with the original capitalization. Do not change case.
3. Write the date as `YYYY-MM-DD`.
4. Write quantity as a whole number. Remove thousands separators but keep every digit: `1,200` becomes `1200`.
5. Write unit_value as a number in dollars.
6. Compute transfer_total = quantity * unit_value. Round to two decimal places.
7. Check that every field is present and the JSON is valid.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names or codes.
- Do not drop digits when removing commas.
- Do not invent a transfer number or item code.
- Do not put quantity or unit_value in quotes.

## Examples

### Example 1
Input:
Transfer TR-2041 dated 14 March 2026. Moved 120 case of Steel hinge (code FX-3381) at $2.50 per case from Bay North to Dock East.
Output:
{"transfer_no": "TR-2041", "date": "2026-03-14", "from_location": "Bay North", "to_location": "Dock East", "item_code": "FX-3381", "item_name": "Steel hinge", "quantity": 120, "unit_value": 2.5, "unit": "case", "transfer_total": 300.0}

### Example 2
Input:
Transfer TR-3090 on 2026-05-02. Moved 1,250 each of Copper washer (code CW-0917) valued at $0.40 each from Harbor Supply Co storeroom to Line Two.
Output:
{"transfer_no": "TR-3090", "date": "2026-05-02", "from_location": "Harbor Supply Co storeroom", "to_location": "Line Two", "item_code": "CW-0917", "item_name": "Copper washer", "quantity": 1250, "unit_value": 0.4, "unit": "each", "transfer_total": 500.0}
