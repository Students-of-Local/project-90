---
name: s0059
description: Summarize one water use, demand, or quality reading for a geographic area as a JSON object with a threshold status.
---

# Water Monitoring Summary (Project 90, <= 3B Tier)

## Output Format

Return ONLY a raw JSON object with exactly these keys, in this order:

{"area": "...", "metric": "...", "reading": 0.0, "unit": "...", "status": "..."}

No markdown fences. No extra text. No extra keys.

## Steps

1. Find the area name. Copy it exactly.
2. Decide the metric: use (water use), demand (demand), or quality (quality, turbidity, contaminant). Write one of: use, demand, quality.
3. Find the reading number. Write it as a JSON number, not a string.
4. Find the unit: mgd, mg/L, or NTU. Write it exactly.
5. Find the limit number.
6. If reading is greater than limit, status is exceeds_limit. Otherwise status is within_limit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write the reading as a string like "4.2".
- Do not invent a unit that is not in the input.
- Do not use exceeds_limit when reading equals limit.

## Examples

### Example 1
Input: Riverbend District water use reading is 4.2 mgd. The limit is 5.0 mgd.
Output:
{"area": "Riverbend District", "metric": "use", "reading": 4.2, "unit": "mgd", "status": "within_limit"}

### Example 2
Input: Harbor Zone turbidity measured 1.8 NTU against a limit of 1.0 NTU.
Output:
{"area": "Harbor Zone", "metric": "quality", "reading": 1.8, "unit": "NTU", "status": "exceeds_limit"}
