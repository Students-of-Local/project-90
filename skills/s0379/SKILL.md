---
name: s0379
description: Summarise design, structure specification, materials, colour, equipment, estimated cost and construction time for one building element from a project packet, as a JSON object.
---

# Architect Design Information Summary (Project 90, <= 3B Tier)

You read a project packet and prepare the design information for one building element. The packet contains a design schedule, a structure specification, a material and finish schedule, an equipment list, and cost lines. Your job is to find each value and write it into the JSON shape below.

## Output Format

Return only one JSON object with these keys in this order: `element`, `structure`, `materials`, `color`, `equipment`, `estimated_cost`, `construction_time`. No markdown fences, no prose before or after.

```
{"element": {"name": "<text>", "design_status": "<enum>"},
 "structure": {"system": "<enum>", "span_m": <number>, "load_kpa": <number>},
 "materials": {"primary": "<text>", "finish": "<text>"},
 "color": {"code": "<text>", "name": "<text>"},
 "equipment": [{"item": "<text>", "quantity": <integer>, "line_total": <number>}],
 "estimated_cost": {"total": <number>, "basis": "<enum>"},
 "construction_time": {"start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD"}}
```

## Steps

1. Find the element name and its design phase. Copy the name exactly, with its original capitalization, for example `Harbor Atrium Canopy`. Map the phase to `schematic`, `design_development`, or `construction_documents` using the cue words in the packet.
2. Read the structure specification. Map the system to `steel_frame`, `cast_in_place_concrete`, `timber_frame`, or `masonry_bearing`. Copy the span in metres and the live load in kPa as numbers.
3. Read the material and finish schedule. Copy `primary` and `finish` exactly as written.
4. Read the colour line. Copy the code (for example `RAL 7016`) and the colour name. If no name is given, use an empty string.
5. Read the equipment list. For each item, copy the name exactly, the quantity as an integer, and compute `line_total` = quantity x unit cost. Remove thousands separators from the unit cost: `1,875` becomes `1875`. Keep every digit.
6. Compute `estimated_cost.total` = material cost + labour cost, plus contingency when the packet states a contingency percent. Contingency is material plus labour multiplied by the percent divided by 100. When there is a contingency, `basis` is `materials_labour_contingency`; otherwise `basis` is `materials_labour` and `total` is material plus labour.
7. Compute `construction_time`: `start_date` is copied as written. `end_date` is `start_date` plus `duration_weeks` x 7 days. Write it as `YYYY-MM-DD`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop digits when removing commas: `233,000` becomes `233000`.
- Do not change capitalization of names: `Harbor Atrium Canopy` stays as written.
- Do not write the percent sign into numbers; `7.5%` becomes `7.5` in `contingency` math only.
- Do not invent equipment items or colour names that are not in the packet.
- Do not use `Equipment` quantities as costs; `line_total` multiplies quantity by unit cost.

## Examples

### Example 1
Input packet (abridged): Design schedule: element `Harbor Atrium Canopy`, phase design development. Structure: steel frame, clear span 14.5 m, live load 2.4 kPa. Finish: S355 hot-rolled steel, PT-2 powder coat, colour RAL 7016 anthracite grey. Equipment: Motorised louvre actuator, 4 units at 1,875 each. Costs: material 233,000, labour 118,500, contingency 7.5%. Schedule: start 2026-05-04, 11 weeks.

Output:
{"element": {"name": "Harbor Atrium Canopy", "design_status": "design_development"}, "structure": {"system": "steel_frame", "span_m": 14.5, "load_kpa": 2.4}, "materials": {"primary": "S355 hot-rolled steel", "finish": "PT-2 powder coat"}, "color": {"code": "RAL 7016", "name": "anthracite grey"}, "equipment": [{"item": "Motorised louvre actuator", "quantity": 4, "line_total": 7500}], "estimated_cost": {"total": 378405, "basis": "materials_labour_contingency"}, "construction_time": {"start_date": "2026-05-04", "end_date": "2026-07-20"}}

### Example 2
Input packet (abridged): Element `Quarry Stair Core`, phase construction documents. Structure: cast-in-place concrete, span 6.0 m, load 4.8 kPa. Finish: exposed board-form concrete, colour none stated. Equipment: none. Costs: material 90,000, labour 64,250, no contingency. Schedule: start 2026-09-01, 6 weeks.

Output:
{"element": {"name": "Quarry Stair Core", "design_status": "construction_documents"}, "structure": {"system": "cast_in_place_concrete", "span_m": 6.0, "load_kpa": 4.8}, "materials": {"primary": "Concrete", "finish": "exposed board-form concrete"}, "color": {"code": "", "name": ""}, "equipment": [], "estimated_cost": {"total": 154250, "basis": "materials_labour"}, "construction_time": {"start_date": "2026-09-01", "end_date": "2026-10-13"}}
