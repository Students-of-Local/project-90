---
name: s0379
description: Summarize design, structure, materials, color, equipment, estimated cost and construction time from an architectural project brief.
---

# Architecture Project Specification Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else. No markdown fences.

{"project": "...", "design": "...", "structure": "...", "materials": [{"item": "...", "quantity": 0}], "color": "...", "equipment": ["..."], "estimated_cost_usd": 0, "construction_weeks": 0}

## Steps

1. Read the whole brief.
2. Copy the project name exactly as written, with its original capitalization. Drop only a trailing revision code.
3. Copy the design description, structural system, and color/finish text as written.
4. For each material, copy the name exactly and the quantity as an integer. Remove thousands separators: `4,200` becomes `4200`. Each comma stands for three more digits, so keep every digit.
5. Copy each equipment item name exactly.
6. Estimated cost: take the base cost in dollars and remove separators. Apply the stated contingency percent if the brief asks for an estimate including contingency: cost = base * (1 + percent/100). Write the result as a number, not a string.
7. Construction time: convert the stated duration to whole weeks. Months are 4 weeks each only if the brief says so; otherwise use the stated weeks directly.
8. Check that every key is present, every number is a number (not a string), and no extra keys exist.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add prose.
- Do not change the capitalization of names: `Harbor Supply Co` stays `Harbor Supply Co`.
- Do not drop digits when removing commas: `233,000` becomes `233000`.
- Do not return numbers as strings. `"52"` is wrong; `52` is right.
- Do not invent materials or equipment that are not in the brief.
- Do not round the cost unless the brief states a rounding rule.
- The contingency applies only when the brief asks for it; otherwise report the base cost.

## Examples

### Example 1
Input:
Project: Harbor Annex (rev C)
Design: Two-storey civic annex with curved glass frontage
Structure: Steel moment frame
Materials: Brick veneer 4,200 units; Structural steel 185,000 kg
Color: Slate grey with white trim
Equipment: Passenger elevator; Rooftop HVAC unit
Base cost: $2,450,000. Contingency 8.5%.
Construction: 52 weeks.
Output:
{"project": "Harbor Annex", "design": "Two-storey civic annex with curved glass frontage", "structure": "Steel moment frame", "materials": [{"item": "Brick veneer", "quantity": 4200}, {"item": "Structural steel", "quantity": 185000}], "color": "Slate grey with white trim", "equipment": ["Passenger elevator", "Rooftop HVAC unit"], "estimated_cost_usd": 2450000, "construction_weeks": 52}

### Example 2
Input:
Project: Quillon Depot Expansion
Design: Single-storey warehouse extension
Structure: Precast concrete panels on steel columns
Materials: Precast panel 96 pcs; Anchor bolt 1,140 pcs
Color: Natural concrete, galvanized doors
Equipment: Overhead crane
Base cost $880,000; contingency 10%. Construction 30 weeks.
Output:
{"project": "Quillon Depot Expansion", "design": "Single-storey warehouse extension", "structure": "Precast concrete panels on steel columns", "materials": [{"item": "Precast panel", "quantity": 96}, {"item": "Anchor bolt", "quantity": 1140}], "color": "Natural concrete, galvanized doors", "equipment": ["Overhead crane"], "estimated_cost_usd": 880000, "construction_weeks": 30}
