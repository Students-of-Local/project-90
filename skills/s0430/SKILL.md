---
name: s0430
description: Simulate annual AC energy production and performance ratio of a solar PV system from its site, array, irradiance and loss data.
---

# PV Generation System Simulation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:

{"system_name": "...", "annual_ac_energy_kwh": 0.0, "performance_ratio": 0.0, "specific_yield_kwh_per_kwp": 0.0, "optimization_note": "..."}

No markdown fences. No extra prose.

## Steps

1. Copy the system name exactly, character for character, with its original capitalization.
2. Read dc_kwp (kWp), annual GTI (kWh/m2), the four losses (as percentages), inverter efficiency (percent), and the dominant loss label.
3. Total combined loss fraction = 1 - (1 - soiling/100)(1 - temperature/100)(1 - wiring/100)(1 - mismatch/100).
4. Annual DC energy (kWh) = dc_kwp * annual_gti_kwh_per_m2 * (1 - total combined loss fraction). Note: dc_kwp is in kWp and GTI is kWh/m2 with a reference irradiance of 1 kW/m2.
5. Annual AC energy (kWh) = annual DC energy * inverter_efficiency/100.
6. Specific yield (kWh/kWp) = annual AC energy / dc_kwp.
7. Performance ratio = specific yield / (annual_gti_kwh_per_m2) rounded to 4 decimals.
8. Set optimization_note from the dominant loss: soiling -> "loss-dominant-soiling", temperature -> "loss-dominant-temperature", wiring -> "loss-dominant-wiring", mismatch or none -> "no-dominant-loss".
9. Remove thousands separators: 233,000 becomes 233000; every digit is kept.

## Traps (Do Not Do These)

- Do not add losses; they combine multiplicatively.
- Do not change the capitalization of the system name, even when it starts the line.
- The optimization note uses the dominant loss label exactly as stated, not the largest number you compute.

## Examples

### Example 1
Input facts: Cedar Ridge Array, dc 480.0, GTI 1650.0, losses soiling 2.5 temperature 6.0 wiring 1.5 mismatch 1.0, inverter 97.0, dominant temperature.
Output:
{"system_name": "Cedar Ridge Array", "annual_ac_energy_kwh": 0.0, "performance_ratio": 0.0, "specific_yield_kwh_per_kwp": 0.0, "optimization_note": "loss-dominant-temperature"}

### Example 2
Input facts: Harbor Supply Co Plant, dc 1200.0, GTI 1400.0, all losses 2.0, inverter 96.5, dominant none.
Output:
{"system_name": "Harbor Supply Co Plant", "annual_ac_energy_kwh": 0.0, "performance_ratio": 0.0, "specific_yield_kwh_per_kwp": 0.0, "optimization_note": "no-dominant-loss"}
