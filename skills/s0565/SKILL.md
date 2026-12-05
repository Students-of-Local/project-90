---
name: s0565
description: Extract the database entry fields (sample ID, collection date, analyte, value, unit, status) from a lab record for input into a lab database.
---

# Input Lab Data Into Database (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"sample_id": "...", "collection_date": "YYYY-MM-DD", "analyte": "...", "value": 0, "unit": "...", "status": "entered"}

No markdown fences. No extra prose.

## Steps

1. Find the line starting with `Sample ID`. Copy the identifier exactly, keeping its original capitalization and punctuation.
2. Find the line starting with `Collected`. Convert the date to YYYY-MM-DD.
3. Find the line starting with `Analyte`. Copy the analyte name exactly, keeping original capitalization.
4. Find the result value. Remove thousands separators; keep every digit (`1,250` becomes `1250`).
5. Find the unit. Copy it into the `unit` field using the same spelling as the record.
6. Find the `Reference max` value. If the value is greater than the reference max, set `status` to `flagged`; otherwise set `status` to `entered`. A value equal to the reference max is `entered`.
7. Check that every key is present and that `value` is a number, not a string.

## Traps (Do Not Do These)

- Do not change the capitalization of the sample ID or analyte name.
- Do not drop digits when removing commas.
- Do not write `value` as a string.
- Do not mark `flagged` when the value only equals the reference max.

## Examples

### Example 1
Input:
Sample ID: SMP-20417
Collected: 04 March 2026
Analyte: Glucose
Result: 112 mg/L
Reference max: 140

Output:
{"sample_id": "SMP-20417", "collection_date": "2026-03-04", "analyte": "Glucose", "value": 112, "unit": "mg/L", "status": "entered"}

### Example 2
Input:
Sample ID: Harbor Supply Co-881
Collected: 17 January 2026
Analyte: Lactate Dehydrogenase
Result: 1,250 U/L
Reference max: 1000

Output:
{"sample_id": "Harbor Supply Co-881", "collection_date": "2026-01-17", "analyte": "Lactate Dehydrogenase", "value": 1250, "unit": "U/L", "status": "flagged"}
