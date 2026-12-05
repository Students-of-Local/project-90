---
name: s1370
description: Compute and record welding, soldering and brazing machine settings for a new job from its job sheet.
---

# Compute and record settings for new work (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"job_number": "...", "part_name": "...", "process": "mig|tig|stick", "current_a": N, "voltage_v": N, "wire_feed_m_per_min": N, "travel_speed_mm_per_min": N, "gas_flow_l_per_min": N, "heat_input_kj_per_mm": N}

No markdown fences. No extra keys. No prose.

## Steps

1. Copy `job_number` and `part_name` exactly as written, with original capitalization.
2. Read the welding process (MIG, TIG or stick) and use it as `process`.
3. Read the base metal and plate thickness in mm.
4. Read the wire or electrode diameter in mm.
5. Read the target heat input (kJ/mm), target travel speed (mm/min) and target gas flow (L/min).
6. Set `travel_speed_mm_per_min` to the target travel speed.
7. Set `gas_flow_l_per_min` to the target gas flow.
8. Set `heat_input_kj_per_mm` to the target heat input.
9. Compute current: current_a = heat_input_kj_per_mm * 1000 * 3.0 * thickness_mm / (travel_speed_mm_per_min / 60 ... use the rule in scripts/answer.py.
10. Compute voltage, then wire feed, from the process and wire diameter as scripts/answer.py does.
11. Round every number to one decimal place.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of `job_number` or `part_name`.
- Do not invent fields. Do not drop fields.
- Do not compute heat input from first principles; use the stated target.
- When removing thousands separators, keep every digit (`1,200` becomes `1200`).

## Examples

### Example 1
Input: Job JB-4471 (Bracket Assembly): mild steel 6.0 mm, MIG fillet, 1.2 mm wire, Argon 75/CO2 25. Targets: heat input 0.9 kJ/mm, travel 400 mm/min, gas 15 L/min.
Output:
{"job_number": "JB-4471", "part_name": "Bracket Assembly", "process": "mig", "current_a": 0.0, "voltage_v": 0.0, "wire_feed_m_per_min": 0.0, "travel_speed_mm_per_min": 400.0, "gas_flow_l_per_min": 15.0, "heat_input_kj_per_mm": 0.9}
