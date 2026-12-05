---
name: s1436
description: Extract the shipment id and the received and rejected counts from a shipment record. A script computes the usable count and usable percentage.
---

# Extract Shipment Counts (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"shipment_id": "<shipment id copied exactly>", "received_count": <integer>, "rejected_count": <integer>}

No markdown fences. No extra text.

## Steps

1. Find the shipment identifier (for example SH-3795, RCV-5199, SHP-7213). Copy it exactly, character for character, with its original capitalization and prefix. Do not lowercase it, and do not drop a capital letter even when it begins the input or a sentence.
2. Find the total units received (ordered/qty/units received). Write it as an integer. If it has thousands separators, remove the commas and keep every digit: each comma stands for three more digits, so `5,238` becomes `5238` and `233,000` becomes `233000`.
3. Find the units rejected at inspection. Write it as an integer. Keep every digit.
4. Do not compute the usable count or the percentage yourself. Only output the three fields above.

## Traps (Do Not Do These)

- Do not change the case of the shipment id.
- Do not drop digits when removing commas.
- Do not output usable_count, usable_percent or any other field.
- Do not add a percent sign or any text outside the JSON.

## Examples

### Example 1
Input: Shipment SH-4471 from Harbor Supply Co: 1,200 units received, 84 rejected at inspection.
Output:
{"shipment_id": "SH-4471", "received_count": 1200, "rejected_count": 84}

### Example 2
Input: Shipment LT-0092 from Quillon Depot: received 233,000 units, rejected 1,745.
Output:
{"shipment_id": "LT-0092", "received_count": 233000, "rejected_count": 1745}
