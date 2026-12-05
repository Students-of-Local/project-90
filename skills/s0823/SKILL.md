---
name: s0823
description: Compute the corrected lens power for a refractive error when the vertex distance changes.
---

# Calculate Corrections for Refractive Errors (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"patient_name": "<name copied exactly>", "eye": "OD" or "OS", "corrected_sphere": <number>, "corrected_cylinder": <number>, "corrected_axis": <integer 0-180>}

## Steps

1. Copy patient_name exactly as written, with its original capitalization.
2. Copy eye as OD or OS.
3. Read measured_sphere, measured_cylinder, measured_axis, measured_vertex_mm and target_vertex_mm.
4. Vertex correction: convert the vertex distance from millimeters to meters (divide by 1000). Compute the equivalent power at the target vertex with the vergence formula: F_target = F_measured / (1 - d_change * F_measured), where d_change = (target_vertex_mm - measured_vertex_mm) / 1000.
5. Apply that formula to the sphere. Keep the cylinder and axis unchanged unless the cylinder is also converted, in which case apply the same formula to the sphere-plus-cylinder meridians.
6. Round the corrected sphere and cylinder to two decimals. Do not round the axis.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add a field not listed in the output format.
- Do not swap measured_vertex_mm and target_vertex_mm.
- Do not divide the vertex distance by 10 when it is already in millimeters; convert it to meters by dividing by 1000.
- Copy the patient name with its original capitalization.

## Examples

### Example 1
Input facts: patient_name=Harbor Supply Co, eye=OD, measured_sphere=-4.0, measured_cylinder=-1.0, measured_axis=90, measured_vertex_mm=12.0, target_vertex_mm=14.0
Output:
{"patient_name": "Harbor Supply Co", "eye": "OD", "corrected_sphere": -4.13, "corrected_cylinder": -1.0, "corrected_axis": 90}
