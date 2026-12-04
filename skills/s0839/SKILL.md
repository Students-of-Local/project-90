---
name: s0839
description: Plan which beam modifying devices (compensator, shield, wedge filter) to use for a radiation treatment, outputting a JSON device plan.
---

# Beam Modifier Planning (Project 90, <= 3B Tier)

## Output Format

Output ONLY one JSON object with exactly these keys, no fences, no prose:

{"treatment_site": "<site>", "devices": ["<device>", ...], "shielding_required": "yes" or "no", "organ_at_risk": "<organ>"}

## Steps

1. Copy `treatment_site` exactly as written, keeping original capitalization.
2. Copy `sensitive_organ` exactly as written into `organ_at_risk`.
3. Build `devices` as a list:
   - If `surface_contour_irregular` is yes, add "compensator".
   - If `wedge_angle_deg` is greater than 0, add "wedge_filter".
   - Set `shielding_required` to "yes" if `organ_dose_limit_cgy` is less than half of `prescribed_dose_cgy`, else "no". If "yes", add "shield".
   - If no device was added, set `devices` to ["none"].
4. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write the word "yes" as a boolean; use the strings "yes" or "no".
- Do not invent devices outside compensator, shield, wedge_filter, none.
- Copy names character for character.

## Examples

### Example 1
Input: site Left Breast, prescribed 5000 cGy, organ Left Lung limit 2000 cGy, surface regular, wedge 30 degrees.
Output:
{"treatment_site": "Left Breast", "devices": ["wedge_filter", "shield"], "shielding_required": "yes", "organ_at_risk": "Left Lung"}

### Example 2
Input: site Nasal Cavity, prescribed 6000 cGy, organ Left Eye limit 1000 cGy, surface irregular, wedge 0 degrees.
Output:
{"treatment_site": "Nasal Cavity", "devices": ["compensator", "shield"], "shielding_required": "yes", "organ_at_risk": "Left Eye"}
