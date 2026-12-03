---
name: s0823
description: Compute corrected spectacle lens power (sphere, cylinder, axis) for a refractive error, including vertex-distance compensation.
---

# Calculate Corrections for Refractive Errors (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"eye": "<eye label>", "sphere": <number>, "cylinder": <number>, "axis": <integer>}

## Steps

1. Copy the eye label exactly as written (OD, OS, OU).
2. Read sphere and cylinder as signed numbers.
3. Read the axis as an integer in degrees.
4. If the vertex distance changes, compensate the sphere and cylinder power. Compute the effective power F' = F / (1 - d * F), where d is the change in distance in metres (new minus old, divided by 1000), F is the original power, and F' the corrected power. Apply the formula separately to the sphere and to the sphere-plus-cylinder meridian, then recompute the cylinder as the difference.
5. Round sphere and cylinder to the nearest 0.25 diopter.
6. Keep the axis unchanged unless the record states otherwise.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not drop the sign of sphere or cylinder.
- Do not change the axis when only vertex distance changes.
- Do not convert millimetres to metres incorrectly: 13.5 mm is 0.0135 m.

## Examples

### Example 1
Input: Eye OD, sphere -2.25, cylinder -0.75, axis 90, vertex 12.0 mm to 13.5 mm.
Output:
{"eye": "OD", "sphere": -2.5, "cylinder": -0.75, "axis": 90}

### Example 2
Input: Eye OS, sphere +1.50, cylinder 0.00, axis 0, vertex unchanged.
Output:
{"eye": "OS", "sphere": 1.5, "cylinder": 0.0, "axis": 0}
