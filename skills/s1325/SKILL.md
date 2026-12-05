---
name: s1325
description: Verify each telecom equipment database record against the field scan for a site and output one JSON verdict per record plus counts.
---

# Database Verification (Project 90, <= 3B Tier)

You get a database export (model, serial, rack per asset tag) and a field scan log for one site.
For each database record, decide whether the field scan confirms it.

## Output Format

Output ONE JSON object. No ``` fences, no other text.

{"site": "<site name>", "results": [{"asset_tag": "<tag>", "decision": "<value>"}], "verified_count": 0, "exception_count": 0}

- site: the site name copied character for character from the input.
- results: one entry per database record, in the SAME ORDER as the database export. Never skip or reorder.
- asset_tag: copied character for character (keep capitals and dashes).
- verified_count and exception_count are plain whole numbers.

## Decision values (exact rules)

1. Field scan says not found / no response / not located / missing: `not_found_in_field`. Stop for this record.
2. Otherwise compare three things, database vs field:
   - model
   - serial
   - rack (location)
   Two texts are SAME if they are equal after ignoring upper/lower case and extra spaces. Any other difference (one digit, one letter, a different rack number) is a MISMATCH.
3. Count the mismatches:
   - 0 mismatches: `verified`
   - only the model differs: `model_mismatch`
   - only the serial differs: `serial_mismatch`
   - only the rack differs: `location_mismatch`
   - 2 or 3 things differ: `multiple_mismatch`

Note: `not_found_in_field` is only for units the scan did not locate. A unit that was found but has a wrong value is a mismatch.

## Steps

1. Copy the site name.
2. List the asset tags in database order.
3. For each tag, find its field scan line. Apply the decision rules above.
4. verified_count = number of `verified` results. exception_count = number of all other results.
5. Check: verified_count + exception_count equals the number of results.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not treat a case difference (`vr5-10442` vs `VR5-10442`) as a mismatch.
- Do not treat a one-character difference as a match.
- Do not use any name, tag or number from the example below. Take every value only from the current input.
- Do not invent records that are not in the database export.

## Example

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input:
Site: Marlow Junction Exchange
DATABASE EXPORT
A-4410 | Corvane R5 | SN CV5-20817 | Rack 12
A-4411 | Ostrel M2 | SN OM2-00455 | Rack 07
A-4412 | Pellin X1 | SN PX1-77120 | Rack 02
A-4413 | Dunmar T7 | SN DT7-33100 | Rack 11
FIELD SCAN
A-4410 found: Corvane R5, SN cv5-20817, Rack 12
A-4411 found: Ostrel M2, SN OM2-00455, Rack 09
A-4412 not found (no response)
A-4413 found: Dunmar T9, SN DT7-33100, Rack 14

Reasoning:
- A-4410: only letter case differs in serial, so same. 0 mismatches: verified.
- A-4411: rack 07 vs 09: location_mismatch.
- A-4412: not found: not_found_in_field.
- A-4413: model and rack differ: multiple_mismatch.

Output:
{"site": "Marlow Junction Exchange", "results": [{"asset_tag": "A-4410", "decision": "verified"}, {"asset_tag": "A-4411", "decision": "location_mismatch"}, {"asset_tag": "A-4412", "decision": "not_found_in_field"}, {"asset_tag": "A-4413", "decision": "multiple_mismatch"}], "verified_count": 1, "exception_count": 3}
