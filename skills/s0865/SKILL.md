---
name: s0865
description: Write a short clerical report and tally records from a veterinary or laboratory animal-care register.
---

# Animal-Care Clerical Report (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, with exactly these keys:
{"unit": "<unit name>", "total_animals": <integer>, "records_filed": <integer>, "records_missing_signature": <integer>, "report_status": "complete" or "incomplete"}

No markdown fences. No extra prose.

## Steps

1. Copy the unit name exactly as it appears in the register header, with its original capitalization (for example `Animal Care Unit A`).
2. Count the animal rows listed in the register. That number is total_animals.
3. Count the care records marked filed. That number is records_filed.
4. Count the care records marked unsigned. That number is records_missing_signature.
5. report_status is `complete` only when records_missing_signature is 0. Otherwise it is `incomplete`.
6. Check that every integer is written as plain digits with no commas.

## Traps (Do Not Do These)

- Do not change the unit name's capitalization.
- Do not write numbers with thousands separators; `1,200` becomes `1200`.
- Do not count header rows as animals.
- Do not output a status other than `complete` or `incomplete`.

## Examples

### Example 1
Input: Register for Animal Care Unit A lists 14 animals. 12 records are marked filed. 2 records are marked unsigned.
Output:
{"unit": "Animal Care Unit A", "total_animals": 14, "records_filed": 12, "records_missing_signature": 2, "report_status": "incomplete"}

### Example 2
Input: Register for Research Colony North lists 230 animals. 1,200 records are marked filed. 0 records are marked unsigned.
Output:
{"unit": "Research Colony North", "total_animals": 230, "records_filed": 1200, "records_missing_signature": 0, "report_status": "complete"}
