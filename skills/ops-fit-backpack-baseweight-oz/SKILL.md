---
name: ops-fit-backpack-baseweight-oz
description: Route one backpacking weight, soccer xG, or running shoe mileage JSON/CSV specification (3 standards) into a compact two-key JSON envelope with handler first and input second.
---

# Backpacking Gear, Soccer xG & Running Shoe Mileage Suite (3 Standards)

Return one compact single-line JSON object with exactly two keys, in this order:
1. `"handler"`: the exact task ID from the routing table matching the single top-level key in the user's JSON object, even when its value is `{}` or `null`.
2. `"input"`: the complete original JSON object copied verbatim, preserving every nested key, string, number, boolean, null, and array order.

- Output ONLY one compact single-line JSON object (no newlines, no indentation, no markdown fences, no commentary).
- Never compute, filter, sort, drop, add, or alter any value inside `"input"`.

## Routing Table (choose exactly one handler)

| top-level JSON key | handler |
| --- | --- |
| `"pack"` | `ops-fit-backpack-baseweight-oz` |
| `"shots"` | `ops-fit-soccer-xg-shot-rollup` |
| `"shoes"` | `ops-fit-strava-shoe-mileage-log` |

## Example 1

Input:
{"pack":{"items":[{"id":"tent","grams":900,"group":"pack"},{"id":"hat","grams":60,"group":"worn"}]}}

Output:
{"handler":"ops-fit-backpack-baseweight-oz","input":{"pack":{"items":[{"id":"tent","grams":900,"group":"pack"},{"id":"hat","grams":60,"group":"worn"}]}}}

## Example 2

Input:
{"shoes":{"shoes":[{"id":"pegasus","threshold_km":650}],"activities":[{"id":"r1","shoe_id":"pegasus","km":12.5}]}}

Output:
{"handler":"ops-fit-strava-shoe-mileage-log","input":{"shoes":{"shoes":[{"id":"pegasus","threshold_km":650}],"activities":[{"id":"r1","shoe_id":"pegasus","km":12.5}]}}}
