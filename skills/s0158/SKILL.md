---
name: s0158
description: Maintain logistics shipment records per a corporate records policy, producing status, retention class and review flags.
---

# Maintain Logistics Records (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object with a single key `records`, an array with one object per input shipment, in input order. Each object has keys `shipment_id`, `status`, `retention_class`, `needs_review`. No markdown fences, no prose.

## Steps

1. Read the policy value `extended_retention_min_days`.
2. For each shipment, copy `shipment_id` exactly, character for character, including capitalization.
3. Set `status` from `event`: delivered -> "delivered"; in transit / departed / en route -> "in_transit"; exception / damaged / lost / refused -> "exception".
4. Set `retention_class`: if `age_days` is greater than or equal to `extended_retention_min_days`, use "extended"; otherwise "standard".
5. Set `needs_review` to true only when `status` is "exception"; otherwise false.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of shipment IDs (e.g. keep `SH-1042`).
- "extended" applies at the threshold itself (>=), not only above it.
- Do not invent records or drop any input shipment.

## Examples

### Example 1
Policy extended_retention_min_days = 365.
Shipments: SH-1042, event delivered, age 400; SH-2088, event exception, age 30.
Output:
{"records": [{"shipment_id": "SH-1042", "status": "delivered", "retention_class": "extended", "needs_review": false}, {"shipment_id": "SH-2088", "status": "exception", "retention_class": "standard", "needs_review": true}]}
