---
name: s1483
description: Calculate load weights for each aircraft cargo compartment from a load chart plus a cargo worksheet, with zero failures.
---

# Aircraft Compartment Load Weight (Project 90, <= 3B Tier)

## Output Format

Output exactly one JSON object. No ``` fences, no prose, no extra keys.

{
  "tail_number": "<copied from input>",
  "flight_number": "<copied from input>",
  "compartments": [
    {"name": "<chart row name>", "container_id": "<chart row container>",
     "tare_kg": 0.0, "load_weight_kg": 0.0, "max_gross_kg": 0.0,
     "remaining_kg": 0.0, "status": "within_limit"}
  ],
  "total_load_kg": 0.0,
  "overall_status": "within_limits"
}

## Steps

1. Copy `tail_number` and `flight_number` character for character (same capitalization, same spaces).
2. Make one compartment object per chart row, in the chart's printed order. Never drop, add, or reorder rows.
3. `tare_kg` and `max_gross_kg` come from that chart row.
4. `load_weight_kg` = `tare_kg` + the `gross_kg` of every cargo line whose compartment equals that row's name. A row with no cargo lines has `load_weight_kg` = `tare_kg` (0.0 when tare is 0.0).
5. `remaining_kg` = `max_gross_kg` - `load_weight_kg`. It may be negative.
6. `status` = `"over_limit"` only when `load_weight_kg` is strictly greater than `max_gross_kg`. Equal or less is `"within_limit"`. The label "within" does not mean "close to"; only equality-to-or-below counts.
7. `total_load_kg` = sum of every `load_weight_kg`, one decimal.
8. `overall_status` = `"over_limit"` if any compartment status is `"over_limit"`, else `"within_limits"`.
9. Write every number with one decimal, digits only. Remove thousands separators but keep every digit: `233,000` becomes `233000`; `1,250.5` becomes `1250.5`. No units, no `kg`, no currency.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not copy any name, ID, or number from the examples below; take every value from the current input.
- Do not change capitalization of copied names (`Forward Hold`, not `forward hold`).
- Do not treat load equal to the limit as over.
- Do not omit a compartment that has no cargo lines.
- Do not round to whole kilograms and do not drop the decimal.

## Examples

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input (excerpt): flight tail `VQ-2291`, flight `VA 118`; chart rows: `Forward Hold` / `AKE-4471` / tare 82.0 / max gross 3,200.0; `Aft Hold` / `AKE-4472` / tare 96.0 / max gross 4,100.0; `Bulk Hold` / `BULK-01` / tare 0.0 / max gross 1,500.0. Cargo lines: `LD-1041` `Forward Hold` 1000.0; `LD-1042` `Forward Hold` 250.5; `LD-1043` `Aft Hold` 2000.0.

Output:
{"tail_number":"VQ-2291","flight_number":"VA 118","compartments":[{"name":"Forward Hold","container_id":"AKE-4471","tare_kg":82.0,"load_weight_kg":1332.5,"max_gross_kg":3200.0,"remaining_kg":1867.5,"status":"within_limit"},{"name":"Aft Hold","container_id":"AKE-4472","tare_kg":96.0,"load_weight_kg":2096.0,"max_gross_kg":4100.0,"remaining_kg":2004.0,"status":"within_limit"},{"name":"Bulk Hold","container_id":"BULK-01","tare_kg":0.0,"load_weight_kg":0.0,"max_gross_kg":1500.0,"remaining_kg":1500.0,"status":"within_limit"}],"total_load_kg":3428.5,"overall_status":"within_limits"}

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input (excerpt): flight tail `KP-7734`, flight `NV 402`; chart rows: `Forward Hold` / `AKE-9910` / tare 80.0 / max gross 1,000.0; `Aft Hold` / `AKE-9911` / tare 96.0 / max gross 2,000.0. Cargo lines: `LD-2201` `Aft Hold` 2000.0.

Output:
{"tail_number":"KP-7734","flight_number":"NV 402","compartments":[{"name":"Forward Hold","container_id":"AKE-9910","tare_kg":80.0,"load_weight_kg":80.0,"max_gross_kg":1000.0,"remaining_kg":920.0,"status":"within_limit"},{"name":"Aft Hold","container_id":"AKE-9911","tare_kg":96.0,"load_weight_kg":2096.0,"max_gross_kg":2000.0,"remaining_kg":-96.0,"status":"over_limit"}],"total_load_kg":2176.0,"overall_status":"over_limit"}
