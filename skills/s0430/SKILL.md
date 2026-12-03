---
name: s0430
description: Simulate annual AC energy production, capacity factor and performance ratio of a PV system from its design inputs.
---

# PV System Performance Simulation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"system_name": "<name>", "dc_capacity_kw": <number>, "annual_ac_energy_kwh": <number>, "capacity_factor_percent": <number>, "performance_ratio": <number>}

No markdown fences. No extra prose.

## Steps

1. Copy the system name exactly, with original capitalization.
2. DC capacity (kW) = module_count x module_rated_w / 1000.
3. Performance ratio = (1 - system_loss/100) x (1 - temperature_loss/100) x (inverter_efficiency/100).
4. Annual AC energy (kWh) = DC capacity x annual POA irradiation x performance ratio.
5. Capacity factor (%) = annual AC energy / (DC capacity x 8760) x 100.
6. Round performance ratio to 4 decimals; round energy and capacity factor to 1 decimal.

## Traps (Do Not Do These)

- Do not treat percent losses as fractions without dividing by 100.
- Do not drop digits when reading numbers with thousands separators; `400,000` is `400000`.
- Do not output the irradiation value as the energy value.

## Examples

### Example 1
Input: Harbor Ridge Array has 400 modules rated 400 W each, inverter efficiency 97.0%, annual POA irradiation 1800 kWh/m2, system loss 10.0%, temperature loss 5.0%.
Output:
{"system_name": "Harbor Ridge Array", "dc_capacity_kw": 160.0, "annual_ac_energy_kwh": 220236.7, "capacity_factor_percent": 15.7, "performance_ratio": 0.7866}
