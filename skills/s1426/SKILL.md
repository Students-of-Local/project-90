---
name: s1426
description: Reconcile biomass plant parts inventory against reorder thresholds and open purchase orders and report reorder decisions and inventory value.
---

# Biomass Plant Parts Inventory Reconciliation (Project 90)

## Output Format

Return one JSON object only. No markdown fences, no prose.

```
{"plant": "<plant name>", "as_of": "YYYY-MM-DD", "parts": [{"part_number": "...", "description": "...", "effective_on_hand": 0, "reorder_decision": "reorder|no_reorder|reorder_covered_by_open_po", "reorder_quantity": 0, "inventory_value": 0.0}]}
```

## Steps

1. Copy `plant` exactly, with original capitalization.
2. Copy `as_of` as YYYY-MM-DD.
3. For each part, in input order, copy `part_number` and `description` exactly, with original capitalization and dashes.
4. Compute `effective_on_hand` = stock_on_hand + received_since_count. Remove thousands separators but keep every digit (`1,250` becomes `1250`).
5. Set `reorder_decision`:
   - If effective_on_hand is at or above reorder_threshold: `no_reorder`. The equal case counts as at or above.
   - Else, if effective_on_hand + open_po_quantity is at or above reorder_threshold: `reorder_covered_by_open_po`.
   - Else: `reorder`.
6. Set `reorder_quantity`: if decision is `reorder`, reorder_threshold minus (effective_on_hand + open_po_quantity), as an integer. Otherwise 0.
7. Set `inventory_value` = effective_on_hand multiplied by unit_cost, rounded to 2 decimals.
8. Check that the output has one entry per input part, in input order.

## Traps

- Do not wrap the output in fences.
- Do not drop parts that need no reorder.
- A count of exactly the threshold is `no_reorder`, not a reorder.
- Count received-since-count units in effective on hand, not in open PO quantity.

## Examples

Input fact: plant `Ridgeway Biomass Plant`, as_of 2026-03-14, part `BMP-0417-A` with stock_on_hand 3, threshold 5, open PO 0, unit_cost 84.5, received 0.
Output entry: `{"part_number": "BMP-0417-A", "description": "Hydraulic Feed Auger Bearing", "effective_on_hand": 3, "reorder_decision": "reorder", "reorder_quantity": 2, "inventory_value": 253.5}`

Input fact: part `BMP-0922-C`, stock_on_hand 12, threshold 10, open PO 4, unit_cost 6.25, received 2.
Output entry: `{"part_number": "BMP-0922-C", "description": "Boiler Grate Pin Set", "effective_on_hand": 14, "reorder_decision": "no_reorder", "reorder_quantity": 0, "inventory_value": 87.5}`
