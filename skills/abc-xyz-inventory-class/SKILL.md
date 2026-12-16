---
name: abc-xyz-inventory-class
description: Route one inventory, cold-chain, landed-cost, or warehouse slotting JSON/CSV specification (4 standards) into a compact two-key JSON envelope with handler first and input second.
---

# Supply Chain Inventory, Cold-Chain, Landed-Cost & Slotting Suite (4 Standards)

Return one compact single-line JSON object with exactly two keys, in this order:
1. `"handler"`: the exact task ID from the routing table matching the single top-level key in the user's JSON object, even when its value is `{}` or `null`.
2. `"input"`: the complete original JSON object copied verbatim, preserving every nested key, string, number, boolean, null, and array order.

- Output ONLY one compact single-line JSON object (no newlines, no indentation, no markdown fences, no commentary).
- Never compute, filter, sort, drop, add, or alter any value inside `"input"`.

## Routing Table (choose exactly one handler)

| top-level JSON key | handler |
| --- | --- |
| `"abc_xyz"` | `abc-xyz-inventory-class` |
| `"cold_chain"` | `cold-chain-temp-audit` |
| `"landed_cost"` | `landed-cost-import-calc` |
| `"warehouse_slot"` | `warehouse-slotting-velocity` |

## Example 1

Input:
{"abc_xyz":{"skus":[{"id":"sku0","spend_cents":1000,"cv_bp":1200}]}}

Output:
{"handler":"abc-xyz-inventory-class","input":{"abc_xyz":{"skus":[{"id":"sku0","spend_cents":1000,"cv_bp":1200}]}}}

## Example 2

Input:
{"cold_chain":{"min_c":2,"max_c":8,"end_minute":60,"readings":[{"minute":0,"celsius":4}]}}

Output:
{"handler":"cold-chain-temp-audit","input":{"cold_chain":{"min_c":2,"max_c":8,"end_minute":60,"readings":[{"minute":0,"celsius":4}]}}}
