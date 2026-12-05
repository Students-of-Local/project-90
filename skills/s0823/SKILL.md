---
name: s0823
description: Compute vertex-distance corrected refractive lens powers from a refraction record.
---

# Calculate corrections for refractive errors (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no fences, no prose:

{"patient": "<name copied exactly>", "eye": "OD|OS", "sphere": <number 2dp>, "cylinder": <number 2dp>, "axis": <integer 0-180>}

## Steps

1. Copy the patient name exactly, original capitalization kept (e.g. `Harbor Supply Co`).
2. Copy the eye as OD or OS. `right eye` means OD, `left eye` means OS.
3. Read sphere, cylinder and axis. Signs are kept: `-4.00` stays `-4.00`.
4. Read vertex distances in millimetres. Convert mm to m by dividing by 1000.
5. Vertex correction: F' = F / (1 - d * F), where d is the vertex distance in metres and F is the power in diopters. Apply it to sphere and cylinder separately, with cylinder taken as the full cylinder power (sphere + cylinder meridian).
6. Corrected cylinder = corrected (sphere + cylinder) - corrected sphere.
7. Axis is unchanged by vertex correction; copy it as an integer.
8. Round sphere and cylinder to 2 decimals. Do not round the intermediate values.

## Traps (Do Not Do These)

- Do not change the sign convention. Negative stays negative.
- Do not swap the vertex-distance direction: moving the lens further from the eye makes a minus lens weaker.
- Do not convert the axis. It stays in degrees.
- Do not output `-0.00`; write `0.00`.
- A missing cylinder means 0; axis is then 0.

## Examples

### Example 1
Input: Patient Harbor Supply Co, right eye, sphere -4.00, cylinder -1.50, axis 90, vertex from 12 mm to 14 mm.
Output:
{"patient": "Harbor Supply Co", "eye": "OD", "sphere": -3.79, "cylinder": -1.36, "axis": 90}

### Example 2
Input: Patient Lindqvist Ray, left eye, sphere +2.25, cylinder 0, vertex from 12 mm to 10 mm.
Output:
{"patient": "Lindqvist Ray", "eye": "OS", "sphere": 2.38, "cylinder": 0.00, "axis": 0}
