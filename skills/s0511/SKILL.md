---
name: s0511
description: Turn a map production job sheet (frame size, ground width, control points in degrees-minutes-seconds with edit notes) into one JSON object with scale, scale bar, contour interval and per-point decimal coordinates, UTM zone and action.
---

# Map Job Sheet to JSON (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words. Keys in this order:

{"map_title": "...", "layout": "map_sheet", "scale_denominator": 0, "scale_bar_1km_cm": 0, "contour_interval_m": 0, "points": [{"name": "...", "longitude_dd": 0.0, "latitude_dd": 0.0, "utm_zone": 0, "action": "add_to_map"}]}

## Steps

1. `map_title`: copy the title character for character (keep capitals), e.g. `Harbor Supply Co Site Diagram`.
2. `layout` from the deliverable:
   - thematic map / base map -> `map_sheet`
   - profile graph / elevation profile -> `profile_chart`
   - schematic diagram / schematic -> `schematic_sheet`
3. For EVERY point row, in the same order (removed points too), write one object:
   - `name`: copy exactly.
   - decimal = degrees + minutes/60 + seconds/3600. Round to 4 decimals (5 or more rounds up).
   - West longitude is NEGATIVE. South latitude is NEGATIVE. East and North are positive.
   - `utm_zone` = whole part of ((longitude + 180) / 6), plus 1. Use the signed longitude.
   - `action` from the edit note:
     - new point / add / digitize -> `add_to_map`
     - revise / correct / relocate -> `update_on_map`
     - remove / retire / delete -> `delete_from_map`
4. If layout is `schematic_sheet` (not to scale): `scale_denominator` 0, `scale_bar_1km_cm` 0, `contour_interval_m` 0. Skip steps 5 and 6.
5. Scale (map_sheet and profile_chart):
   - need = ground width km x 100000 / frame width cm.
   - Standard denominators: 5000, 10000, 25000, 50000, 100000, 250000, 500000, 1000000.
   - `scale_denominator` = the SMALLEST standard value that is >= need (equal is allowed).
   - `scale_bar_1km_cm` = 100000 / scale_denominator (4 decimals max).
6. Contour interval (map_sheet and profile_chart):
   - relief = highest elevation minus lowest elevation, using ONLY points that are NOT removed.
   - Standard intervals: 5, 10, 20, 50, 100, 200, 500.
   - `contour_interval_m` = the SMALLEST standard interval where relief <= 20 x interval. If none, 500.
   - Remove thousands commas from elevations first: `1,250` is 1250.

## Traps (Do Not Do These)

- Do not drop removed points; they stay in `points` with `delete_from_map`.
- Removed points are ignored ONLY for the relief.
- Do not forget the minus sign for W and S.
- Seconds divide by 3600, minutes by 60.
- Do not pick a scale smaller than need; a bigger denominator is a smaller scale.
- Do not write numbers as text. `utm_zone` and `scale_denominator` are whole numbers.

## Examples

### Example 1
Input:
MAP PRODUCTION JOB SHEET
Title: Cedar Ridge Trail Survey
Deliverable: thematic map
Frame width on sheet: 20 cm
Ground width to cover: 4.2 km
Control point register (lon | lat | elev | edit note)
Ridge Gate | 117°32'15" W | 34°10'30" N | 410 m | new point
Mill Spring | 117°30'00" W | 34°12'45" N | 655 m | revise
Old Quarry | 117°28'30" W | 34°11'00" N | 520 m | remove

Work: need = 4.2 x 100000 / 20 = 21000, so scale 25000; bar = 100000/25000 = 4. Kept elevations 410 and 655, relief 245; 10 x 20 = 200 is too small, 20 x 20 = 400 fits, so interval 20. Ridge Gate longitude 117 + 32/60 + 15/3600 = 117.5375, west so -117.5375; zone = whole part of (62.4625/6 = 10.41) = 10, plus 1 = 11.

Output:
{"map_title": "Cedar Ridge Trail Survey", "layout": "map_sheet", "scale_denominator": 25000, "scale_bar_1km_cm": 4, "contour_interval_m": 20, "points": [{"name": "Ridge Gate", "longitude_dd": -117.5375, "latitude_dd": 34.175, "utm_zone": 11, "action": "add_to_map"}, {"name": "Mill Spring", "longitude_dd": -117.5, "latitude_dd": 34.2125, "utm_zone": 11, "action": "update_on_map"}, {"name": "Old Quarry", "longitude_dd": -117.475, "latitude_dd": 34.1833, "utm_zone": 11, "action": "delete_from_map"}]}

### Example 2 (schematic diagram, southern and eastern hemispheres)
Input:
Title: Harbor Supply Co Site Diagram
Deliverable: schematic diagram
Frame width on sheet: 18 cm
Ground width to cover: 1.5 km
Gate A | 12°30'00" E | 41°54'00" S | 12 m | new point
Tank Farm | 12°31'30" E | 41°53'30" S | 8 m | correct

Output:
{"map_title": "Harbor Supply Co Site Diagram", "layout": "schematic_sheet", "scale_denominator": 0, "scale_bar_1km_cm": 0, "contour_interval_m": 0, "points": [{"name": "Gate A", "longitude_dd": 12.5, "latitude_dd": -41.9, "utm_zone": 33, "action": "add_to_map"}, {"name": "Tank Farm", "longitude_dd": 12.525, "latitude_dd": -41.8917, "utm_zone": 33, "action": "update_on_map"}]}
