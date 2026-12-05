---
name: s1426
description: Report reorder status, order quantity, and on-hand value for each part in a biomass plant parts ledger.
---

# Biomass Plant Parts Inventory (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with key `parts`, an array with one object per part, in the same order as the ledger. Each object has exactly these keys:
- `part_number` (string, copied exactly)
- `description` (string, copied exactly)
- `status` (string): `below_reorder` or `at_or_above_reorder`
- `order_quantity` (integer)
- `on_hand_value` (number, dollars)

No markdown fences. No prose outside the JSON.

## Steps

1. Read each part record in the ledger. Copy `part_number` and `description` exactly, with original capitalization.
2. Compare `on_hand_qty` with `reorder_point`.
   - If `on_hand_qty` is strictly less than `reorder_point`, set `status` to `below_reorder`.
   - Otherwise (equal or greater), set `status` to `at_or_above_reorder`. Note: equal to the reorder point is NOT below reorder.
3. Set `order_quantity`:
   - If `below_reorder`: `order_up_to - on_hand_qty`.
   - If `at_or_above_reorder`: `0`.
4. Compute `on_hand_value` = `on_hand_qty * unit_cost`, rounded to 2 decimal places.
5. Keep every part in the ledger, in input order. Do not drop or reorder parts.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not treat equal to reorder point as below reorder.
- Do not drop parts that are above reorder; report them with order_quantity 0.
- When a quantity or cost has thousands separators, remove the commas and keep every digit (`1,250` becomes `1250`).
- Keep string facts exactly as written, including capital letters (`Grate Drive Belt` stays `Grate Drive Belt`).

## Examples

### Example 1
Input:
Parts ledger:
- BP-2290 | Feed auger bearing | on hand 3 | reorder point 5 | order up to 12 | unit cost 84.50
- BP-1107 | Grate drive belt | on hand 9 | reorder point 4 | order up to 10 | unit cost 31.25
Output:
{"parts": [{"part_number": "BP-2290", "description": "Feed auger bearing", "status": "below_reorder", "order_quantity": 9, "on_hand_value": 253.5}, {"part_number": "BP-1107", "description": "Grate drive belt", "status": "at_or_above_reorder", "order_quantity": 0, "on_hand_value": 281.25}]}

### Example 2
Input:
Parts ledger:
- BP-3050 | Fuel Screw Conveyor Flight | on hand 5 | reorder point 5 | order up to 8 | unit cost 1,200.00
Output:
{"parts": [{"part_number": "BP-3050", "description": "Fuel Screw Conveyor Flight", "status": "at_or_above_reorder", "order_quantity": 0, "on_hand_value": 6000.0}]}
