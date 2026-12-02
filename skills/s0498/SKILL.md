---
name: s0498
description: Compute earth curvature and refraction, atmospheric scale, traverse misclosure, adjusted azimuth and level-run elevation from survey field notes, returning one JSON object.
---

# Survey Corrections and Traverse Calculations (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"station": "<name>", "curvature_refraction_correction_m": <number>, "atmospheric_scale_correction_ppm": <number>, "traverse_misclosure_m": <number>, "adjusted_azimuth_deg": <number>, "level_run_elevation_m": <number>}

No markdown fences. No prose.

## Steps

1. Read the station name, sight distance, temperature, pressure, humidity, traverse legs, closing bearing, start elevation, backsight and foresight.
2. Curvature and refraction: correction = -0.0673 * (D/1000)^2 metres, where D is sight distance in metres. Round to 4 decimals.
3. Atmospheric scale: ppm = 281.8 - 0.29065 * P / (1 + 0.00366 * T), where P is pressure in hPa and T is temperature in C. Round to 2 decimals.
4. Traverse misclosure: sum of leg north components and sum of east components, with north = L*cos(bearing) and east = L*sin(bearing). Misclosure = sqrt(sumN^2 + sumE^2). Round to 4 decimals.
5. Adjusted azimuth: the computed closing bearing from the traverse sums, corrected by the closing bearing difference. Round to 4 decimals.
6. Level-run elevation = start elevation + backsight - foresight. Round to 3 decimals.
7. Check every constraint before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys.
- Do not write numbers as strings.

## Examples

### Example 1
Input: station Alder Knoll, D=1250, T=14.5, P=1008, legs 300@45 and 400@135, closing 225, start 210, BS 1.420, FS 0.870.
Output:
{"station": "Alder Knoll", "curvature_refraction_correction_m": -0.1051, "atmospheric_scale_correction_ppm": -2.31, "traverse_misclosure_m": 0.0, "adjusted_azimuth_deg": 225.0, "level_run_elevation_m": 210.55}
