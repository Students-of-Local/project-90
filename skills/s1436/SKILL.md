---
name: s1436
description: Compute the usable item count and usable percentage of a shipment from its received and rejected counts.
---

# Compute Usable Amounts of Items in Shipments (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"shipment_id": "<shipment id copied exactly>", "usable_count": <integer>, "usable_percent": <number>}

No markdown fences. No extra text.

## Steps

1. Find the shipment identifier. Copy it exactly, character for character, with its original capitalization and prefix.
2. Find the received count (total units received). Write it as an integer. If it has thousands separators, remove the commas and keep every digit.
3. Find the rejected count (units rejected). Write it as an integer.
4. usable_count = received_count minus rejected_count.
5. usable_percent = usable_count divided by received_count, times 100, rounded to one decimal place.
6. Output the JSON object.

## Traps (Do Not Do These)

- Do not change the case of the shipment id.
- Do not turn the rejected count into the usable count without subtracting.
- When removing commas from a number, keep every digit: `233,000` becomes `233000`.
- Do not add a percent sign; `usable_percent` is a plain number.

## Examples

### Example 1
Input: Shipment SH-4471 from Harbor Supply Co: 1,200 units received, 84 rejected at inspection.
Output:
{"shipment_id": "SH-4471", "usable_count": 1116, "usable_percent": 93.0}

### Example 2
Input: Shipment LT-0092 from Quillon Depot: received 233,000 units, rejected 1,745.
Output:
{"shipment_id": "LT-0092", "usable_count": 231255, "usable_percent": 99.3}
