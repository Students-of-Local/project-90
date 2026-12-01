---
name: s0392
description: Extract structure dimensions and derive material quantities from a blueprint or structural specification note.
---

# Blueprint Dimensions and Material Requirements (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no fences, no prose:

{"structure": "<name>", "dimensions": {"length_m": <num>, "width_m": <num>, "height_m": <num>}, "materials": [{"material": "<concrete|steel|timber|masonry>", "quantity": <num>, "unit": "<m3|kg|m2>"}]}

## Steps

1. Find the structure name exactly as written.
2. Read length, width and height in metres. Convert units if stated otherwise.
3. Find the primary material named.
4. For concrete, quantity is volume = length x width x height in m3.
5. For masonry or timber, quantity is area = length x width in m2.
6. For steel, quantity is kg as stated in the note; if not stated, use 0.
7. Output one materials entry for the primary material.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent a material not named in the note.
- Do not round intermediate values; round the final quantity to 2 decimals.

## Examples

### Example 1
Input: Pump House Slab, 12.5 m long, 8.0 m wide, 0.3 m thick, reinforced concrete.
Output:
{"structure": "Pump House Slab", "dimensions": {"length_m": 12.5, "width_m": 8.0, "height_m": 0.3}, "materials": [{"material": "concrete", "quantity": 30.0, "unit": "m3"}]}
