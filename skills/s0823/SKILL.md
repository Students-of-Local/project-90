---
name: s0823
description: From a clinic refraction record, calculate minus-cylinder transposition, spherical equivalent and vertex-compensated contact lens power as one JSON object.
---

# Refraction Corrections (Project 90, <= 3B Tier)

## Output Format

One JSON object only. No ``` fences, no extra words. Keys in this order:

{"eye": "OD", "minus_sphere": 0.0, "minus_cylinder": 0.0, "minus_axis": 90, "spherical_equivalent": 0.0, "compensation": "applied", "contact_sphere": 0.0, "contact_cylinder": 0.0, "contact_axis": 90}

- eye: exactly `OD` (right eye) or `OS` (left eye).
- compensation: exactly `applied` or `not_needed`.
- Axes are whole numbers. All other values are plain numbers (not text).

## Steps

1. Find the FINAL subjective (manifest) refraction for the eye asked about. Ignore autorefractor, keratometry, and old glasses lines. Read sphere (S), cylinder (C), axis (A), and the vertex distance in mm (d).
2. Minus-cylinder form:
   - If C is negative: minus_sphere = S, minus_cylinder = C, minus_axis = A.
   - If C is positive (transpose): minus_sphere = S + C, minus_cylinder = -C, minus_axis = A + 90 when A is 90 or less, else A - 90.
3. spherical_equivalent = minus_sphere + minus_cylinder / 2. Write it exactly (3 decimals allowed, e.g. -4.375).
4. Two meridian powers: F1 = minus_sphere, F2 = minus_sphere + minus_cylinder.
5. If both |F1| and |F2| are below 4.00: compensation = `not_needed`; contact_sphere = minus_sphere; contact_cylinder = minus_cylinder.
   (A power of exactly 4.00 counts as 4.00 or more.)
6. Otherwise compensation = `applied`. For each of F1 and F2:
   Fc = F / (1 - m * F), where m = d / 1000 (12 mm gives 0.012).
   Round each Fc to the nearest 0.25 (halves go away from zero).
   contact_sphere = rounded Fc1. contact_cylinder = rounded Fc2 - rounded Fc1.
7. contact_axis = minus_axis.
8. Check: minus_cylinder is zero or negative; axes are 1 to 180; copy `OD`/`OS` exactly.

## Traps (Do Not Do These)

- Do not use plus-cylinder values in the answer. Always transpose to minus.
- Do not compensate a power under 4.00. Do not skip it for 4.00 or more.
- Rounding is to 0.25 steps (-4.27 becomes -4.25, -5.60 becomes -5.50).
- Do not change the sign of a sphere when transposing; the sphere only gets C added.
- Do not use a different eye's line.

## Examples

### Example 1
Input:
```
Harbor Eye Clinic - Refraction Record
Auto: OD -5.75 -1.00 x 175   OS -5.50 -1.25 x 005
Old glasses OD -5.00 sph
Final subjective (vertex 12 mm):
  OD -6.00 +1.50 x 180
  OS -5.25 +1.00 x 010
Eye asked: right eye
```
Work: C is +1.50, so S = -6.00 + 1.50 = -4.50; C = -1.50; A = 180 - 90 = 90.
SE = -4.50 + (-1.50/2) = -5.25. F1 = -4.50, F2 = -6.00; |F2| is 4 or more, so compensate.
Fc1 = -4.50 / (1 + 0.012 x 4.50) = -4.50 / 1.054 = -4.27, rounds to -4.25.
Fc2 = -6.00 / (1 + 0.012 x 6.00) = -6.00 / 1.072 = -5.60, rounds to -5.50.
contact_cylinder = -5.50 - (-4.25) = -1.25.
Output:
{"eye": "OD", "minus_sphere": -4.5, "minus_cylinder": -1.5, "minus_axis": 90, "spherical_equivalent": -5.25, "compensation": "applied", "contact_sphere": -4.25, "contact_cylinder": -1.25, "contact_axis": 90}

### Example 2
Input:
```
Final Rx OS (left eye): +1.00 -0.75 x 170, BVD 13 mm
```
Work: C is negative, so keep it. SE = 1.00 - 0.375 = 0.625. F1 = 1.00, F2 = 0.25, both under 4.00.
Output:
{"eye": "OS", "minus_sphere": 1.0, "minus_cylinder": -0.75, "minus_axis": 170, "spherical_equivalent": 0.625, "compensation": "not_needed", "contact_sphere": 1.0, "contact_cylinder": -0.75, "contact_axis": 170}
