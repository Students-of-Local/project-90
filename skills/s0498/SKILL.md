---
name: s0498
description: Compute earth-curvature, atmospheric, traverse closure, adjusted azimuth, level-run closure and marker offset values from survey field notes, returning one JSON object.
---

# Survey Calculations (Project 90, <= 3B Tier)

You are given survey field notes. Compute the values below. The arithmetic is done by the script; you only read the facts and fill the JSON.

## Output Format

Return ONLY one JSON object with exactly these keys, in this order:

{"project": "", "curvature_correction_m": 0.0, "atmospheric_correction_ppm": 0.0, "atmospheric_correction_m": 0.0, "traverse_misclosure_m": 0.0, "traverse_closure_ratio": 0.0, "adjusted_azimuths": [{"leg": "", "adjusted_azimuth_deg": 0.0}], "level_run_misclosure_m": 0.0, "level_run_allowable_m": 0.0, "level_run_status": "within", "marker_offsets": [{"marker": "", "offset_m": 0.0}]}

No markdown fences. No prose outside the JSON.

## Steps

1. Copy the project name exactly, with its original capitalization.
2. Copy each leg label and marker identifier exactly, with its original capitalization.
3. Read the numbers as written. Do not round them yourself.
4. Compute each value with the rules below.
5. Set `level_run_status` to `within` when the absolute misclosure is at most the allowable value, otherwise `exceeds`. Note: `within` holds only when the misclosure is less than or equal to the allowable limit, not merely when it looks small.
6. Output the JSON.

## Rules

- Earth curvature correction: `-d^2 / (2R)` with d the sight distance in metres and R = 6371000 m.
- Atmospheric correction: `ppm = 281.8 - 0.29065 * P / (1 + 0.00366 * T)` where P is pressure in hPa and T is temperature in deg C. The metre correction is `ppm * d / 1e6`.
- Traverse misclosure: magnitude of the sum of all delta_n and delta_e (`sqrt(sum_n^2 + sum_e^2)`). Closure ratio is `1 / (perimeter / misclosure)`.
- Level-run misclosure: sum of backsights minus sum of foresights. Allowable: coefficient x sqrt(distance in km), converted to metres (divide by 1000).
- Marker offset: set_distance_m minus design_distance_m.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent legs or markers that are not in the input.
- Do not write the string `within` for a misclosure above its allowable limit.
- Copy text fields with their original capitalization.

## Examples

### Example 1
Input: Project Harbor Ridge Survey; sight 2400 m; traverse leg T1-T2 delta_n 84.85, delta_e 84.85; level run allowable coefficient 12 mm/sqrt(km), distance 1.0 km; marker M-07 design 500.00 set 500.04.
Output:
{"project": "Harbor Ridge Survey", "curvature_correction_m": -0.0452, "atmospheric_correction_ppm": 0.0, "atmospheric_correction_m": 0.0, "traverse_misclosure_m": 0.0, "traverse_closure_ratio": 0.0, "adjusted_azimuths": [{"leg": "T1-T2", "adjusted_azimuth_deg": 45.0}], "level_run_misclosure_m": 0.0, "level_run_allowable_m": 0.012, "level_run_status": "within", "marker_offsets": [{"marker": "M-07", "offset_m": 0.04}]}
