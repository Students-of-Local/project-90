---
name: s0565
description: Extract the fields of a lab record (sample log, assay readout or specimen register) into one database-ready JSON record.
---

# Input data into databases (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:
{"sample_id": "...", "collection_date": "YYYY-MM-DD", "analyte": "...", "result_value": 0, "unit": "...", "status": "..."}

No markdown fences. No prose before or after.

## Steps

1. Find the sample identifier. Copy it character for character with its original capitalization, including any prefix such as `LAB-`.
2. Find the collection date. Write it as YYYY-MM-DD.
3. Find the analyte name. Copy it exactly as written.
4. Find the numeric result. Remove thousands separators but keep every digit: `1,250` becomes `1250`.
5. Find the unit. Use one of: mg/L, ug/mL, cells/uL, percent. Write `%` or `percent` as `percent`.
6. Find the status. Use `final` for final or released, `preliminary` for preliminary or pending review, `void` for void or invalidated.
7. Check every key is present and every value uses the allowed form.

## Traps (Do Not Do These)

- Do not change the capitalization of the sample identifier or analyte.
- Do not drop digits when removing commas.
- Do not use any unit or status word outside the allowed lists.
- Do not wrap the output in fences.

## Examples

### Example 1
Input: Sample LAB-20417 drawn 3 Feb 2026. Glucose result 1,250 mg/L, released.
Output: {"sample_id": "LAB-20417", "collection_date": "2026-02-03", "analyte": "Glucose", "result_value": 1250, "unit": "mg/L", "status": "final"}

### Example 2
Input: Specimen Harbor Supply Co batch HS-88 collected 2026-01-15, WBC 4200 cells/uL, pending review.
Output: {"sample_id": "HS-88", "collection_date": "2026-01-15", "analyte": "WBC", "result_value": 4200, "unit": "cells/uL", "status": "preliminary"}
