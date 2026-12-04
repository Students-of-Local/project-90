---
name: s0379
description: Summarize architectural design information (structure, materials, color, equipment, estimated cost, construction time) from a project packet.
---

# Architect Design Information Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"project": "...", "structure_type": "...", "primary_material": "...", "color_finish": "...", "equipment_count": 0, "estimated_cost_usd": 0, "construction_weeks": 0}

## Steps

1. Copy the project name exactly, keeping original capitalization.
2. Choose structure_type from: steel_frame, timber_frame, concrete_frame, masonry_bearing.
3. Copy the primary material and color/finish names exactly.
4. equipment_count is the number of equipment units in the schedule.
5. estimated_cost_usd = quantity * unit_cost_usd + overhead_usd (whole dollars).
6. construction_weeks = crew_weeks_per_unit * quantity / parallel_crews, rounded up to a whole week.
7. Remove thousands separators but keep every digit: 233,000 becomes 233000.

## Traps

- Do not change capitalization of names.
- Do not drop digits when removing commas.
- Do not wrap output in fences.

## Example

Input: Project Harbor Annex Hall. Steel frame. Corten panel cladding, Slate Grey finish. 6 equipment units. Unit cost 4,200 USD, quantity 12, overhead 9,500 USD. Crew 2 weeks per unit, 3 parallel crews.
Output: {"project": "Harbor Annex Hall", "structure_type": "steel_frame", "primary_material": "Corten panel", "color_finish": "Slate Grey", "equipment_count": 6, "estimated_cost_usd": 60900, "construction_weeks": 8}
