---
name: s1386
description: Verify a CNC encoded program against part specifications and blueprints, reporting each discrepancy.
---

# Verify CNC Program Against Specification (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"part_number": "<copied exactly>", "verdict": "match" or "mismatch", "discrepancies": [ ... ]}

Each discrepancy is {"field": "length" or "diameter" or "units", "specified": <number>, "programmed": <number>}.
For units, use 0 for specified mm and 1 for specified inch in the number fields.

## Steps

1. Copy the part number exactly, with its original capitalization and characters.
2. Read the target length and the length tolerance from the specification.
3. Read the programmed length from the encoded program. Compare it: the difference must be within the tolerance. If it is outside, add a length discrepancy.
4. Read the target diameter and the programmed diameter. If they differ, add a diameter discrepancy.
5. Read the program units (G21 means mm, G20 means inch). If the specification and program units differ, add a units discrepancy.
6. If there are no discrepancies, verdict is "match" and discrepancies is []. Otherwise verdict is "mismatch".
7. Remove thousands separators but keep every digit: 1,250 becomes 1250.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not call a length a match when the difference is larger than the tolerance, even if it looks close.
- Do not drop digits when reading numbers.
- Do not invent discrepancies that the specification and program do not show.

## Examples

### Example 1
Input: Part BRK-4410. Length 120.0 mm plus or minus 0.05. Diameter 25.0 mm. Program G21, length 120.0, diameter 25.0.
Output:
{"part_number": "BRK-4410", "verdict": "match", "discrepancies": []}

### Example 2
Input: Part SHF-0712. Length 300.0 mm plus or minus 0.1. Diameter 40.0 mm. Program G21, length 299.4, diameter 40.0.
Output:
{"part_number": "SHF-0712", "verdict": "mismatch", "discrepancies": [{"field": "length", "specified": 300.0, "programmed": 299.4}]}
