---
name: s1498
description: Determine whether cargo can be transported safely by checking the load against vehicle capacity, securing points, and stability factor in a loading and securing document.
---

# Cargo Transportation Capability (s1498, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, no markdown fences, no prose:

{"vehicle_id": "<copy vehicle_id exactly>", "cargo_name": "<copy cargo_name exactly>", "cargo_weight_kg": <number>, "max_capacity_kg": <number>, "securing_points": <integer>, "required_securing_points": <integer>, "stability_factor": <number>, "min_stability_factor": <number>}

## Steps

1. Copy vehicle_id and cargo_name exactly as written, with original capitalization (a name at the start of the input keeps its capital letter).
2. Copy cargo_weight_kg and max_capacity_kg as numbers. Remove thousands separators but keep every digit (233,000 becomes 233000; each comma stands for three digits).
3. Copy securing_points and required_securing_points as integers, and stability_factor and min_stability_factor as numbers.
4. Do not compute any comparison yourself. The renderer decides capacity, securing and stability.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add any text outside the JSON.
- Do not invent values that are not in the document.
- Keep every digit when removing commas from numbers.

## Examples

### Example 1
Input: Vehicle TRL-204 carries Steel coil bundle, weight 18,400 kg, capacity 20,000 kg. Securing points 8 of 8 required. Stability factor 0.82, minimum 0.75.
Output:
{"vehicle_id": "TRL-204", "cargo_name": "Steel coil bundle", "cargo_weight_kg": 18400, "max_capacity_kg": 20000, "securing_points": 8, "required_securing_points": 8, "stability_factor": 0.82, "min_stability_factor": 0.75}

### Example 2
Input: Vehicle CNT-7781 carries Palletized engine parts, weight 22,150 kg, capacity 21,000 kg. Securing points 6 of 8 required. Stability factor 0.68, minimum 0.75.
Output:
{"vehicle_id": "CNT-7781", "cargo_name": "Palletized engine parts", "cargo_weight_kg": 22150, "max_capacity_kg": 21000, "securing_points": 6, "required_securing_points": 8, "stability_factor": 0.68, "min_stability_factor": 0.75}
