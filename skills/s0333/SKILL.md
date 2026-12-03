---
name: s0333
description: Compute the network size needed to meet demand at a target utilization with growth headroom, and say whether to grow, keep or shrink.
---

# Adjust Network Sizes to Meet Volume or Capacity Demands (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order, and nothing else:

{"segment": "<segment name copied exactly>", "required_units": <integer>, "current_units": <integer>, "action": "grow|keep|shrink"}

No markdown fences, no prose.

## Steps

1. Copy the segment name exactly, including capitalization.
2. Read current_capacity_units (current_units) and demand_units.
3. Read target_utilization_percent and growth_headroom_percent. Convert each percent to a fraction by dividing by 100.
4. Compute demand_with_headroom = demand_units * (1 + headroom_fraction).
5. Compute required_units = ceil(demand_with_headroom / target_fraction). Round UP to the next whole number.
6. action: "grow" if required_units > current_units; "shrink" if required_units < current_units; otherwise "keep".
7. Check the JSON: integers are plain numbers (no commas, no quotes), segment is a string.

## Traps (Do Not Do These)

- Do not round required_units down. Always round up.
- Do not divide by the percent number directly; convert percent to fraction first (75 means 0.75).
- Keep every digit of large numbers; remove thousands separators without dropping digits.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input: Segment Harbor Supply Co Floor 3 has capacity 240 units, demand 198 units, target utilization 75%, growth headroom 10%.
Work: 198 * 1.10 = 217.8; 217.8 / 0.75 = 290.4; ceil = 291; 291 > 240 so grow.
Output:
{"segment": "Harbor Supply Co Floor 3", "required_units": 291, "current_units": 240, "action": "grow"}

### Example 2
Input: Segment Westgate Core Link has capacity 96 units, demand 30 units, target utilization 60%, growth headroom 0%.
Work: 30 * 1.0 = 30; 30 / 0.60 = 50; ceil = 50; 50 < 96 so shrink.
Output:
{"segment": "Westgate Core Link", "required_units": 50, "current_units": 96, "action": "shrink"}
