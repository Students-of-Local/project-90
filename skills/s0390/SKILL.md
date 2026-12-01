---
name: s0390
description: Extract part number, material, overall length and tolerance from a mechanical drawing or report description into JSON.
---

# Read Mechanical Drawings (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with exactly these keys:
{"part_number": "<string>", "material": "<steel|aluminum|brass|plastic|titanium>", "length_mm": <number>, "tolerance_mm": <number>}

No markdown fences. No extra prose.

## Steps

1. Find the part identifier (copy it exactly).
2. Find the material word and map it to one allowed value.
3. Find the overall length and convert to millimetres if written in mm; write it as a plain number.
4. Find the plus/minus tolerance and write it as a plain number in millimetres.
5. Output the JSON object.

## Traps

- Do not wrap output in ``` fences.
- Do not add keys not listed above.
- Do not write numbers as strings.

## Examples

Input: Part BRK-204, cold-rolled steel bracket, overall length 152.4 mm, tolerance +/-0.05 mm.
Output: {"part_number": "BRK-204", "material": "steel", "length_mm": 152.4, "tolerance_mm": 0.05}
