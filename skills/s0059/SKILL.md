---
name: s0059
description: Summarize water use, demand, or quality monitoring readings for one geographic area as a JSON object.
---

# Monitor Water Use, Demand, or Quality (Project 90, <= 3B Tier)

## Output Format

Reply with exactly one JSON object and nothing else. No markdown fences, no prose.

{"area": "<area name>", "metric": "use|demand|quality", "status": "normal|elevated|critical", "value": <number>, "unit": "<unit>"}

## Steps

1. Read the input. Identify the area name exactly as written.
2. Pick the metric: "use" if the input talks about consumption or withdrawals, "demand" if it talks about requested or projected need, "quality" if it talks about contaminants, turbidity, pH, or similar.
3. Take the most recent reading for that metric. Copy its number into "value" without rounding.
4. Copy the unit exactly as written (for example "million gallons per day" or "mg/L").
5. Set status: "critical" if the input says so, "elevated" if it says above normal or above limit, otherwise "normal".
6. Check the JSON: keys in the order shown, value is a number (not a string), no extra keys.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write value as a string: 12.5 is correct, "12.5" is wrong.
- Do not invent a unit or area that is not in the input.
- Do not add keys such as "notes" or "source".

## Examples

### Example 1
Input: Area: Northfield basin. Turbidity readings this week: 3.1 NTU (March 2), 4.8 NTU (March 9). The limit is 4.0 NTU and readings above it are elevated.
Output:
{"area": "Northfield basin", "metric": "quality", "status": "elevated", "value": 4.8, "unit": "NTU"}

### Example 2
Input: Area: Riverbend district. Daily withdrawals were 22.0 million gallons per day, which is normal for this season.
Output:
{"area": "Riverbend district", "metric": "use", "status": "normal", "value": 22.0, "unit": "million gallons per day"}
