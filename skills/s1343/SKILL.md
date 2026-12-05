---
name: s1343
description: Record timepiece repair counts by type, serial and model numbers, work performed, and charges from a shop work log.
---

# Watch and Clock Repair Record (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: shop_name, counts, items, total_charge_dollars.
- shop_name: copy the shop name exactly as given.
- counts: one entry per timepiece type that appears, with its quantity.
- items: one entry per timepiece in input order, copying serial_number, model_number and work_performed exactly.
- total_charge_dollars: the sum of all item charges, as a plain number.
No markdown fences. No extra keys. No prose.

## Steps

1. Copy the shop name exactly, keeping its capitalization and suffix.
2. For each timepiece line, copy its type, serial number, model number and work performed exactly.
3. Convert each charge to a plain number: remove the dollar sign and any thousands commas, keeping every digit. 1,250.00 becomes 1250.00.
4. Count the items of each timepiece type.
5. Sum all item charges to get the total. Write it as a plain number.

## Traps (Do Not Do These)

- Do not change capitalization of names or serial numbers.
- When removing commas from a charge, keep every digit: 2,310 becomes 2310, not 231.
- Do not drop items. Every timepiece line becomes one entry in items.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Shop: Tessel Horology Repairs
- wristwatch, serial WA-40213, model Calvet 88, work: Replaced mainspring, charge $145.50
- mantel clock, serial MC-7718, model Arvel 3B, work: Rebushed pivots, charge $1,210.00
Output:
{"shop_name":"Tessel Horology Repairs","counts":[{"timepiece_type":"wristwatch","quantity":1},{"timepiece_type":"mantel clock","quantity":1}],"items":[{"timepiece_type":"wristwatch","serial_number":"WA-40213","model_number":"Calvet 88","work_performed":"Replaced mainspring","charge_dollars":145.5},{"timepiece_type":"mantel clock","serial_number":"MC-7718","model_number":"Arvel 3B","work_performed":"Rebushed pivots","charge_dollars":1210.0}],"total_charge_dollars":1355.5}
