---
name: s0379
description: Extract design, structure, materials, color, equipment, estimated cost and construction time from an architectural project sheet into a structured record.
---

# Architect Project Information Record (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"project_name": "...", "design": "...", "structure": "...", "materials": "...", "color": "...", "equipment": "...", "estimated_cost_usd": 0, "construction_weeks": 0}

No markdown fences. No extra prose.

## Steps

1. Find the project name, design, structure, materials, color, equipment, estimated cost and construction duration in the input.
2. Copy string values character for character with their original capitalization.
3. For the cost, remove commas and currency signs. Keep every digit: `2,330,000` becomes `2330000`.
4. For the duration, write only the whole number of weeks.
5. Check every key is present and every number is an integer.

## Traps (Do Not Do These)

- Do not change capitalization of names.
- Do not drop digits when removing commas.
- Do not write the cost as a float or with a dollar sign.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Project sheet: Harbor Annex Library. Design concept: Terraced Courtyard. Structure: Steel Frame. Materials: Cross-laminated timber, glass. Color: Warm Ochre. Equipment: Rooftop HVAC unit. Budget estimate: $2,330,000. Schedule: 48 weeks.
Output:
{"project_name": "Harbor Annex Library", "design": "Terraced Courtyard", "structure": "Steel Frame", "materials": "Cross-laminated timber, glass", "color": "Warm Ochre", "equipment": "Rooftop HVAC unit", "estimated_cost_usd": 2330000, "construction_weeks": 48}
