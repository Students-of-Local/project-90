---
name: s0498
description: Compute earth-curvature and refraction corrections, traverse closure, azimuths, level-run misclosure and marker residuals from a survey field-notes packet.
---

# Survey Calculations: Curvature, Refraction, Closure, Azimuth (Project 90, <=3B)

Read the packet. Output ONE JSON object with exactly these keys, in this order, and nothing else:

{"project_name": ..., "earth_curvature_correction_m": ..., "atmospheric_refraction_correction_m": ..., "traverse_linear_misclosure_m": ..., "traverse_within_tolerance": ..., "azimuths_deg": [...], "level_run_misclosure_m": ..., "level_run_within_tolerance": ..., "marker_offset_residuals_m": [...]}

No markdown fences. No prose.

## Rules

1. project_name: copy the project name character for character with original capitalization (e.g. `Ridgeway Parcel 7`).
2. Numbers: copy each number exactly. Remove thousands separators but keep every digit (`233,000` -> `233000`).
3. Earth curvature correction (m) = d^2 / (2R), where d is the mean slope distance in metres and R the earth radius in metres. Report it as a positive number.
4. Atmospheric refraction correction (m) = k * d^2 / (2R), with k the refraction coefficient. Report as positive.
5. Traverse linear misclosure (m): sum the legs' north and east components (distance * cos(bearing), distance * sin(bearing), bearings in decimal degrees), take sqrt(dN^2 + dE^2). traverse_within_tolerance is true only when misclosure is less than or equal to the tolerance.
6. azimuths_deg: one value per leg, the bearing normalised to [0, 360).
7. Level run misclosure (m): start elevation + sum(backsights) - sum(foresights) minus the known end elevation. level_run_within_tolerance is true only when the absolute misclosure is at most 0.020 m.
8. marker_offset_residuals_m: measured offset minus design offset per marker, in input order.

## Traps

- Do not confuse slope and horizontal distance; use the slope distance for the curvature formula as the packet states.
- Keep the exact sign of the level-run misclosure.
- A value equal to the tolerance IS within tolerance.

## Example

Input: project `Ridgeway Parcel 7`, R = 6371000, d = 412.6, k = 0.13, two legs, level run closing 0.005 m off.
Output: {"project_name": "Ridgeway Parcel 7", "earth_curvature_correction_m": 0.013, "atmospheric_refraction_correction_m": 0.002, "traverse_linear_misclosure_m": 0.0, "traverse_within_tolerance": true, "azimuths_deg": [45.25, 135.1], "level_run_misclosure_m": 0.005, "level_run_within_tolerance": true, "marker_offset_residuals_m": [0.012]}
