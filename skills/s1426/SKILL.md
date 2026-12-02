---
name: s1426
description: Report reorder status and reorder quantities for biomass plant parts and supply inventory.
---

# Manage Parts and Supply Inventories for Biomass Plants (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences. Keys: plant_name, items, total_reorder_qty.

Each item: part_name, status, reorder_qty.

## Steps

1. Read the plant name exactly as written. Keep original capitalization.
2. For each item, read on_hand, reorder_point, order_qty.
3. status is "reorder" when on_hand is less than or equal to reorder_point. Otherwise status is "ok".
4. reorder_qty is order_qty when status is "reorder", otherwise 0.
5. total_reorder_qty is the sum of reorder_qty over all items.
6. Keep every item in input order.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not drop items.
- "reorder" also applies when on_hand equals reorder_point exactly.
- Copy part names and the plant name character for character, including capitals.

## Examples

### Example 1
Input:
Plant: Harbor Supply Co Station
Feed auger bearing: on hand 2, reorder point 3, order qty 4
Boiler gasket set: on hand 9, reorder point 3, order qty 5
Output:
{"plant_name": "Harbor Supply Co Station", "items": [{"part_name": "Feed auger bearing", "status": "reorder", "reorder_qty": 4}, {"part_name": "Boiler gasket set", "status": "ok", "reorder_qty": 0}], "total_reorder_qty": 4}
