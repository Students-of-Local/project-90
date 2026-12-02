---
name: s1318
description: Compute on-hand parts inventory from a repair shop ledger and decide which parts to reorder and in what quantity.
---

# Maintain Parts Inventories and Order Additional Parts (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `parts` (array) and `total_order_cost` (number). Each element of `parts` has `part_name`, `on_hand`, `order_needed`, `order_quantity`. No markdown fences, no prose.

## Steps

1. Read each part in the ledger. Copy `part_name` exactly, with its original capitalization.
2. Compute on_hand = opening_stock + received - consumed.
3. order_needed is true when on_hand is less than or equal to reorder_threshold. Otherwise false.
4. order_quantity is reorder_qty when order_needed is true, otherwise 0.
5. total_order_cost is the sum over parts of order_quantity * unit_price, rounded to 2 decimals.
6. Keep every part, in ledger order.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of part names.
- order_needed is true at equality (on_hand equal to the threshold counts as needing an order).
- Do not drop parts whose order_quantity is 0.

## Examples

### Example 1
Input: Drum Unit, opening 12, received 4, consumed 9, threshold 5, reorder 10, price 42.5.
Output:
{"parts":[{"part_name":"Drum Unit","on_hand":7,"order_needed":false,"order_quantity":0}],"total_order_cost":0.0}

### Example 2
Input: Fuser Film, opening 3, received 0, consumed 2, threshold 2, reorder 4, price 18.0.
Output:
{"parts":[{"part_name":"Fuser Film","on_hand":1,"order_needed":true,"order_quantity":4}],"total_order_cost":72.0}
