---
name: s0392
description: Read a blueprint/structural-spec note for one concrete element and output its dimensions, materials and concrete volume as one JSON object.
---

# Blueprint Takeoff (Project 90, <= 3B Tier)

You get a short note from a blueprint or structural spec about ONE concrete element
(footing, slab or wall). You report its dimensions, materials and concrete volume.

## Output Format

Reply with ONE JSON object, nothing else. No ``` fences, no explanation.

{"mark": "F1", "element": "footing", "length_ft": 6, "width_ft": 4, "thickness_in": 18, "count": 8, "concrete_psi": "4000", "rebar": "#5", "volume_cuft": 288.0, "volume_cuyd": 10.67}

Exactly these 10 keys, in this order.

## Steps

1. mark: copy the element tag from the input exactly (example F1, S-3).
2. element: one of "footing", "slab", "wall" (lowercase).
3. length_ft: the length in feet, a number.
4. width_ft: the width in feet, a number. For a wall use the wall HEIGHT.
5. thickness_in: the thickness or depth in INCHES, a number.
6. count: how many identical elements (whole number). If the note names one element only, use 1.
7. concrete_psi: the concrete strength as digits in a string, "3000", "4000" or "5000". No comma, no "psi".
8. rebar: the bar size as a string: "#4", "#5" or "#6".
9. volume_cuft = length_ft x width_ft x (thickness_in / 12) x count. Round to 2 decimals.
10. volume_cuyd = volume_cuft / 27. Round to 2 decimals.
11. Write the JSON. Numbers are plain numbers (no quotes, no units, no commas).
    count is a number too. concrete_psi and rebar are quoted strings.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add any text before or after it.
- Do not forget to divide the thickness by 12 (inches to feet).
- Do not forget to multiply by count.
- Do not write "4,000" or "4000 psi"; write "4000".
- Do not write "No. 5" or "5"; write "#5".
- Do not change numbers the input states; copy them as written.
- Do not add keys.

## Examples

### Example 1
Input:
Sheet S-2. Footing F1 is 6 ft long, 4 ft wide and 18 in deep. Quantity: 8. Concrete 4000 psi, #5 bars.

Work: 6 x 4 x (18/12) = 6 x 4 x 1.5 = 36 per footing. 36 x 8 = 288. 288 / 27 = 10.666 -> 10.67.

Output:
{"mark": "F1", "element": "footing", "length_ft": 6, "width_ft": 4, "thickness_in": 18, "count": 8, "concrete_psi": "4000", "rebar": "#5", "volume_cuft": 288.0, "volume_cuyd": 10.67}

### Example 2
Input:
Detail W3: retaining wall, 30 ft long, 8 ft high, 10 in thick, one wall. Specify 3000 psi concrete with #4 bars.

Work: 30 x 8 x (10/12) = 240 x 0.8333 = 200.0. count 1. 200 / 27 = 7.407 -> 7.41.

Output:
{"mark": "W3", "element": "wall", "length_ft": 30, "width_ft": 8, "thickness_in": 10, "count": 1, "concrete_psi": "3000", "rebar": "#4", "volume_cuft": 200.0, "volume_cuyd": 7.41}

## If the checker prints FIX: lines

Change only what the lines say, then reply with the full JSON object again.
