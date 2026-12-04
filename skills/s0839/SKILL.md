---
name: s0839
description: Plan which beam modifying devices (compensator, shield, wedge filter) to use for a radiation treatment; the student extracts facts and render.py picks the devices.
---

# Beam Modifier Planning

You only extract facts. `scripts/render.py` decides the devices and prints the final answer.

## Output Format

Reply with ONE JSON object, no fences, no prose, exactly these keys:

{"treatment_site": "<site>", "organ_at_risk": "<organ>", "prescribed_dose_cgy": <number>, "organ_dose_limit_cgy": <number>, "surface_contour_irregular": "yes" or "no", "wedge_angle_deg": <number>, "shielding_required": "yes" or "no"}

## Steps

1. `treatment_site`: copy the site name character for character, keeping capital letters (e.g. `Nasal Cavity`, `Left Breast`).
2. `organ_at_risk`: copy the organ at risk name character for character (e.g. `Left Eye`, `Spinal Cord`).
3. `prescribed_dose_cgy`: the total prescribed dose as a plain number. Remove thousands commas and keep every digit: `3,900` becomes `3900`, `6,600` becomes `6600`. Not the fractions count.
4. `organ_dose_limit_cgy`: the organ's dose limit ("must stay under", "OAR limit", "dose limit") as a plain number, same comma rule: `2,800` becomes `2800`.
5. `surface_contour_irregular`:
   - "yes" only if the text says irregular / irregular surface / contour irregular / uneven surface.
   - "no" if it says flat, regular, regular surface or contour regular. ("regular" means NO.)
6. `wedge_angle_deg`: the requested wedge angle number (e.g. 45). If no wedge is requested, use 0.
7. `shielding_required`: "yes" if organ_dose_limit_cgy is less than half of prescribed_dose_cgy (limit x 2 < dose), otherwise "no". Equal to half is "no". (render.py recomputes it anyway.)

Ignore fractions, beam energy (MV) and field width.

## Traps

- Do not add a `devices` key; render.py makes it.
- Numbers are JSON numbers, not strings, and have no commas.
- Do not use true/false; use the strings "yes" / "no".
- No ``` fences.

## Example

Input: Plan summary for Left Breast. Prescribed total 5,000 cGy in 25 Fx, 6 MV, 14 cm. Organ at risk Left Lung, must stay under 2,000 cGy. The entrance has a regular surface, and requested wedge 30 degrees.

Reply:
{"treatment_site": "Left Breast", "organ_at_risk": "Left Lung", "prescribed_dose_cgy": 5000, "organ_dose_limit_cgy": 2000, "surface_contour_irregular": "no", "wedge_angle_deg": 30, "shielding_required": "yes"}

Input: Nasal Cavity, 6000 cGy, organ Left Eye limit 3,000 cGy, contour irregular, no wedge requested (0 degrees).

Reply:
{"treatment_site": "Nasal Cavity", "organ_at_risk": "Left Eye", "prescribed_dose_cgy": 6000, "organ_dose_limit_cgy": 3000, "surface_contour_irregular": "yes", "wedge_angle_deg": 0, "shielding_required": "no"}

If render.py prints a FIX line, correct the reply and send it again.
