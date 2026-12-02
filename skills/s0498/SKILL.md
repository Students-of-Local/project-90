---
name: s0498
description: Compute one surveying correction or closure value (curvature, atmospheric, traverse, azimuth, level run, marker placement) and return it as JSON.
---

# Surveying Calculations (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with keys computation, value, unit. No fences, no prose.

{"computation": "<name>", "value": <number>, "unit": "<m|ft|deg>"}

## Steps

1. Identify which computation the input asks for (curvature, atmospheric, traverse closure, azimuth, level run, marker placement).
2. Take the stated numbers exactly as written.
3. Compute the result with the scripted rule for that computation. Do not round before the final step.
4. Round the value to the precision of the input.
5. Emit the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond computation, value, unit.
- Do not swap feet and metres.

## Examples

### Example 1
Input: Compute earth curvature correction for a 1000 m sight.
Output: {"computation": "curvature_correction", "value": 0.0785, "unit": "m"}
