---
name: s1074
description: Complete inventory transfer form fields from an in-house inventory movement log for bookkeeping.
---

# Inventory Transfer Form Entry (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with these keys in this order, and nothing else (no markdown fences, no prose):

{"transfer_reference": "...", "transfer_date": "YYYY-MM-DD", "source_location": "...", "destination_location": "...", "movement_status": "completed|pending|cancelled", "lines": [{"item_name": "...", "item_code": "...", "quantity": 0, "line_value": 0.0}], "total_quantity": 0, "total_value": 0.0}

## Steps

1. Copy transfer_reference, source_location and destination_location exactly as written, with their original capitalization.
2. Convert the transfer date to YYYY-MM-DD.
3. Set movement_status: completed when the move was posted, pending when still awaiting, cancelled when voided.
4. For each item line, in input order, copy item_name and item_code exactly. quantity is a whole number.
5. line_value = quantity times the unit value. Remove thousands separators from numbers; `1,250` is `1250`, and every digit is kept.
6. total_quantity is the sum of the quantities. total_value is the sum of the line values.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names or codes.
- When removing thousands separators, keep every digit.
- Do not add lines the log does not contain.

## Examples

### Example 1
Input: Transfer TR-40213 dated 2026-03-14 moved 12 each of Copy Paper Ream (SKU-0421) at 4.50 from Harbor Store to Cedar Room; status completed.
Output: {"transfer_reference": "TR-40213", "transfer_date": "2026-03-14", "source_location": "Harbor Store", "destination_location": "Cedar Room", "movement_status": "completed", "lines": [{"item_name": "Copy Paper Ream", "item_code": "SKU-0421", "quantity": 12, "line_value": 54.0}], "total_quantity": 12, "total_value": 54.0}
