---
name: s1426
description: Reconcile a biomass plant parts and supply inventory extract into variance, stock position and reorder decision.
---

# Biomass Plant Parts and Supply Inventory Reconciliation (Project 90, <= 3B Tier)

You receive a stock ledger extract for one item at one depot. Read the values, then produce one JSON object with the fields below. Output only the JSON object, with no markdown fences and no prose.

## Output Format

{"depot": "...", "part_no": "...", "book_balance": 0, "variance": 0, "variance_status": "match", "stock_position": 0, "reorder_needed": "no", "reorder_quantity": 0, "reorder_value": 0.0, "usable_for_issue": "yes"}

## Steps

1. Copy `depot` and `part_no` exactly, with original capitalization and suffixes (e.g. `Quillon Depot`, `BX-4410-A`).
2. book_balance = book quantity + receipts - issues.
3. variance = counted quantity - book_balance. Negative is a shortage, positive an overage, zero a match.
4. variance_status: `match` only when variance equals 0; `shortage` when variance is below 0; `overage` when variance is above 0.
5. stock_position = counted quantity + open order quantity.
6. reorder_needed is `yes` only when stock_position is strictly below the reorder point; otherwise `no`.
7. When reorder is needed, reorder_quantity is the smallest multiple of the order multiple that brings stock_position up to the reorder point or above. Otherwise reorder_quantity is 0.
8. reorder_value = reorder_quantity times unit cost, two decimals. Remove thousands separators from numbers; keep every digit (233,000 becomes 233000).
9. usable_for_issue is `yes` only when condition is `serviceable`; quarantined and obsolete stock is `no`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop the depot suffix or change part number case.
- Do not treat a variance of 0 as a shortage.
- A stock position exactly equal to the reorder point needs no reorder.
- Do not round reorder_quantity down to a multiple; round it up.

## Example

Input: Depot Quillon Depot. Part BX-4410-A, book 14, receipts 4, issues 6, counted 11, reorder point 10, multiple 5, unit cost 186.5, open orders 0, serviceable.
Output: {"depot": "Quillon Depot", "part_no": "BX-4410-A", "book_balance": 12, "variance": -1, "variance_status": "shortage", "stock_position": 11, "reorder_needed": "no", "reorder_quantity": 0, "reorder_value": 0.0, "usable_for_issue": "yes"}
