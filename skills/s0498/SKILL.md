---
name: s0498
description: Compute one surveying correction (earth curvature, atmospheric, traverse closure, azimuth, level run, marker placement) and return it as JSON.
---

# Surveying Corrections (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object, no fences, no prose:

{"correction_type": "<type>", "value": <number>, "unit": "<m|ft|deg>"}

## Steps

1. Read the input and identify which correction is requested.
2. Use the matching formula below. Keep all units consistent.
3. Round the value to the precision of the input data.
4. Write the JSON object.

## Formulas

- earth_curvature: correction = d^2 / (2R), with R = 6371000 m.
- atmospheric: refraction correction = 0.0000000123 * d^2 (d in metres, result in metres).
- traverse_closure: closure error = sum of latitudes and departures, reported as the misclosure distance.
- azimuth: add 180 degrees for a back azimuth, normalize to 0-360.
- level_run: correction = sum of backsights minus sum of foresights.
- marker_placement: distance from reference to marker as given.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond correction_type, value, unit.
- Do not mix feet and metres within one answer.

## Examples

### Example 1
Input: Compute earth curvature correction for a sight distance of 1000 m.
Output:
{"correction_type": "earth_curvature", "value": 0.078, "unit": "m"}
