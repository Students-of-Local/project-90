---
name: s1370
description: Compute and record welding/soldering/brazing machine settings for a new job from its spec using shop arithmetic.
---

# Compute and record settings for new work (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object, no markdown fences, no prose:

{"job_id": "<job id exactly as written>", "process": "<MIG|TIG|STICK|FLUX_CORE|SOLDER|BRAZE>", "base_metal": "<base metal exactly as written>", "thickness_mm": <number>, "amperage_a": <number>, "voltage_v": <number>, "wire_feed_m_min": <number>, "travel_speed_mm_s": <number>, "gas_flow_l_min": <number>}

## Steps

1. Copy job_id and base_metal character for character, keeping the original capitalization.
2. Set process from the cue in the spec (MIG/GMAW, TIG/GTAW, stick/SMAW, flux-cored/FCAW, solder, braze).
3. Copy thickness, voltage, wire feed and gas flow as written.
4. Compute amperage from heat input: amperage = heat_input_kj_mm * 1000 * 60 / (arc_efficiency * voltage). Use arc_efficiency as a decimal (80% is 0.8).
5. Compute travel speed from heat input: travel_speed_mm_s = (arc_efficiency * voltage * amperage) / (heat_input_kj_mm * 1000).
6. Round amperage and travel speed to one decimal place. Keep the other numbers as written.
7. Check every field is present, using the right JSON type (numbers are not strings).

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of job_id or base_metal.
- Do not turn 80% into 80; use 0.8.
- Do not invent fields that are not in the output shape.

## Examples

### Example 1
Input: Job JOB-4471, Mild Steel, MIG, 6.0 mm, heat input 1.2 kJ/mm, arc efficiency 80%, voltage 24.0 V, wire feed 7.5 m/min, gas 16.0 L/min.
Output:
{"job_id": "JOB-4471", "process": "MIG", "base_metal": "Mild Steel", "thickness_mm": 6.0, "amperage_a": 250.0, "voltage_v": 24.0, "wire_feed_m_min": 7.5, "travel_speed_mm_s": 4.0, "gas_flow_l_min": 16.0}
