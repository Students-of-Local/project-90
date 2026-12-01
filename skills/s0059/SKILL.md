---
name: s0059
description: Extract one water use, demand, or quality reading for an area as JSON; render.py computes the threshold status.
---

# Water Monitoring Summary

## Output Format

Return ONLY a raw JSON object with exactly these keys:

{"area": "...", "metric": "...", "reading": 0.0, "unit": "...", "limit": 0.0}

No markdown fences. No extra text. No extra keys. Do NOT write a status: a script computes it.

## Steps

1. area: the place name, copied exactly (e.g. "North Mesa", "Pine Hollow").
2. metric: one of `use`, `demand`, `quality`.
   - If the word "demand" appears anywhere in the input, metric is `demand`.
   - "water use" or "usage" -> `use`.
   - quality, turbidity, contaminant -> `quality`.
   - Never write `use` just because the text is about water.
3. reading: the measured/current/recorded value, as a JSON number.
4. unit: one of `mgd`, `mg/L`, `NTU`. "million gallons" means `mgd`.
5. limit: the threshold/limit number (NOT the reading), as a JSON number.

## Traps

- Do not swap reading and limit. The reading is the "measured / current / recorded" value; the limit follows "threshold / limit / against".
- Do not write numbers as strings.
- Do not add a status key.
- Do not use any unit not listed above.

## Examples

Input: Field log (East Bay): the demand measured 2.5 million gallons, threshold 3.0 million gallons.
Output:
{"area": "East Bay", "metric": "demand", "reading": 2.5, "unit": "mgd", "limit": 3.0}

Input: Harbor Zone turbidity measured 1.8 NTU against a limit of 1.0 NTU.
Output:
{"area": "Harbor Zone", "metric": "quality", "reading": 1.8, "unit": "NTU", "limit": 1.0}

The script then prints the final JSON with the status.
