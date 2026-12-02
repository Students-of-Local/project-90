---
name: s1498
description: Determine whether cargo can be transported safely by checking the load against vehicle capacity, securing points, and stability factor in a loading and securing document.
---

# Cargo Transportation Capability (s1498, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, no markdown fences, no prose:

{"vehicle_id": "<copy vehicle_id exactly>", "cargo_name": "<copy cargo_name exactly>", "capacity_ok": true or false, "securing_ok": true or false, "stability_ok": true or false, "transportable": true or false}

## Steps

1. Copy vehicle_id and cargo_name exactly as written, with original capitalization.
2. Read cargo_weight_kg and max_capacity_kg. Remove thousands separators but keep every digit (233,000 becomes 233000).
3. capacity_ok is true only when cargo weight is less than or equal to the maximum capacity.
4. Compare securing points: securing_ok is true only when the provided securing points are greater than or equal to the required securing points.
5. Read the stability factor and the minimum stability factor. stability_ok is true only when the stability factor is greater than or equal to the minimum.
6. transportable is true only when capacity_ok, securing_ok and stability_ok are all true. Otherwise it is false.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add any text outside the JSON.
- A weight equal to the capacity is OK (capacity_ok true).
- Do not invent values that are not in the document.
- Keep every digit when removing commas from numbers.

## Examples

### Example 1
Input: Vehicle TRL-204 carries Steel coil bundle, weight 18,400 kg, capacity 20,000 kg. Securing points 8 of 8 required. Stability factor 0.82, minimum 0.75.
Output:
{"vehicle_id": "TRL-204", "cargo_name": "Steel coil bundle", "capacity_ok": true, "securing_ok": true, "stability_ok": true, "transportable": true}

### Example 2
Input: Vehicle CNT-7781 carries Palletized engine parts, weight 22,150 kg, capacity 21,000 kg. Securing points 6 of 8 required. Stability factor 0.68, minimum 0.75.
Output:
{"vehicle_id": "CNT-7781", "cargo_name": "Palletized engine parts", "capacity_ok": false, "securing_ok": false, "stability_ok": false, "transportable": false}
