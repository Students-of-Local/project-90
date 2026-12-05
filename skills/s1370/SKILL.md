---
name: s1370
description: Compute and record welding, soldering, and brazing machine settings for a new work order.
---

# Compute and Record Machine Settings (Project 90, <= 3B Tier)

## Output Format

Output ONE JSON object, no fences, no prose:

{"work_order": "<copied>", "part_name": "<copied>", "amperage_a": <number>, "voltage_v": <number>, "travel_mm_per_min": <number>, "gas_flow_lpm": <number>}

## Steps

1. Copy `work_order` and `part_name` exactly as written in the input, original capitalization and suffixes included (`Harbor Lift Bracket` stays `Harbor Lift Bracket`).
2. Read the thickness in mm (the material's `thickness_mm`).
3. Read the shop guide values: `amps_per_mm`, `volts_base`, `volts_per_mm`, `gas_flow_lpm_per_mm`, `travel_mm_per_min_base`, `travel_loss_per_mm_pct`.
4. amperage_a = amps_per_mm * thickness.
5. voltage_v = volts_base + volts_per_mm * thickness.
6. travel_mm_per_min = travel_mm_per_min_base * (1 - (travel_loss_per_mm_pct / 100) * (thickness - 1)).
7. gas_flow_lpm = gas_flow_lpm_per_mm * thickness.
8. Round each number to 2 decimal places. Write numbers, not strings.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of `work_order` or `part_name`.
- Do not convert the travel loss percent to a fraction twice; divide by 100 once.
- Do not use the travel loss on the base value when thickness is 1 mm: the loss term is zero there.
- Do not put numbers in quotes.

## Examples

### Example 1
Input: Work order WO-40817 for part Harbor Lift Bracket, mild steel 6 mm, MIG, guide amps_per_mm 22, volts_base 16, volts_per_mm 0.5, gas 1.5 L/min per mm, travel base 300 mm/min, loss 4% per mm.
Output:
{"work_order": "WO-40817", "part_name": "Harbor Lift Bracket", "amperage_a": 132.0, "voltage_v": 19.0, "travel_mm_per_min": 252.0, "gas_flow_lpm": 9.0}

### Example 2
Input: Work order WO-51203 for part Quillon Gusset Plate, stainless 1 mm, TIG, guide amps_per_mm 18, volts_base 11, volts_per_mm 0.2, gas 0.8 L/min per mm, travel base 240 mm/min, loss 3% per mm.
Output:
{"work_order": "WO-51203", "part_name": "Quillon Gusset Plate", "amperage_a": 18.0, "voltage_v": 11.2, "travel_mm_per_min": 240.0, "gas_flow_lpm": 0.8}
