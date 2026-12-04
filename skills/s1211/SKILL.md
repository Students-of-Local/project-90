---
name: s1211
description: Extract the item types and sizes scheduled for printing and mailing from a production order, as JSON.
---

# Production Order: Types and Sizes (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, with no markdown fences and no prose:

{"order_id": "<order number>", "items": [{"item_type": "<type>", "item_size": "<size>"}]}

## Steps

1. Find the order number. Copy it exactly, character for character, including any prefix and capital letters.
2. Find every line item that is scheduled for printing or mailing. Each item has one type and one size.
3. Copy each item type name exactly as written, keeping the original capitalization and wording.
4. Copy each item size exactly as written, including units such as `in`.
5. Keep items in the order they appear in the input. Do not merge, drop or invent items.
6. Check the output against the input before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of item types. `Trifold Brochure` stays `Trifold Brochure`.
- Do not convert sizes to other units or reformat them.
- Do not add items that are not scheduled for printing or mailing.
- Do not invent fields that are not in the output format.

## Examples

### Example 1
Input:
Order PO-30158 for Harbor Supply Co.
Line 1: Postcard, 4 x 6 in, qty 500, scheduled for printing and mailing.
Line 2: Trifold Brochure, 8.5 x 11 in, qty 200, scheduled for printing and mailing.
Output:
{"order_id": "PO-30158", "items": [{"item_type": "Postcard", "item_size": "4 x 6 in"}, {"item_type": "Trifold Brochure", "item_size": "8.5 x 11 in"}]}

### Example 2
Input:
Production order PO-40021. Items: Letter Insert, 5.5 x 8.5 in.
Output:
{"order_id": "PO-40021", "items": [{"item_type": "Letter Insert", "item_size": "5.5 x 8.5 in"}]}
