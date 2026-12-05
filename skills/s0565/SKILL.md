---
name: s0565
description: Extract the database entry fields (sample ID, collection date, analyte, value, unit, status) from a lab record for input into a lab database.
---

# Input Lab Data Into Database

## Output Format

Return one JSON object with exactly these keys and nothing else:

{"sample_id": "...", "collection_date": "YYYY-MM-DD", "analyte": "...", "value": 0, "reference_max": 0, "unit": "...", "status": "entered"}

No markdown fences. No extra prose. A script (render.py) checks the reply and recomputes the final status from `value` and `reference_max`, so both numbers must be copied correctly.

## Steps

1. `sample_id`: find the sample identifier (label `Sample ID`, `Smpl ID`, or a bare identifier such as `SMP-...`, `SPL-...`, `LQ-...`, `BIO-...`). Copy it character for character, keeping capitalization, punctuation and digits.
2. `collection_date`: the date the sample was COLLECTED (not received, not run). Write it as YYYY-MM-DD.
3. `analyte`: copy the analyte / assay name exactly, keeping original capitalization and spacing (for example `Alanine aminotransferase`, `Total protein`).
4. `value`: the measured RESULT (labels `Result`, `Value`, `Conc.`, `result ...`, `= ...`) as a plain number. Remove thousands separators but keep every digit: `233,000` becomes `233000`, `1,250` becomes `1250`. Each comma stands for three more digits. Not a string.
5. `reference_max`: the upper reference limit (labels `ULN`, `Ref max`, `Upper ref limit`, `ceiling`, `maximum`, `cap`) as a plain number, same comma rule. Do not confuse it with the result.
6. `unit`: one of `mg/L`, `ug/mL`, `ng/mL`, `%`, `cells/uL`, `U/L`, `mmol/L`. Map `mg per L` to `mg/L`, `cells/µL` to `cells/uL`, `µg/mL` to `ug/mL`.
7. `status`: `flagged` ONLY when `value` is strictly greater than `reference_max`. Otherwise `entered`.
   - 396 vs 300: 396 is bigger, so `flagged`.
   - 45 vs 45: equal, so `entered` (equal is NOT flagged).
   - 112 vs 140: smaller, so `entered`.
   Notes such as "review before release" or "verify" do not change status; only the numbers do.

## Traps

- Do not change capitalization of the sample ID or analyte.
- Do not drop digits when removing commas.
- Do not write numbers as strings.
- Do not use the received date.
- Equal to the limit is `entered`; only strictly above is `flagged`.

## Examples

### Example 1
Input:
Sample ID: SMP-20417
Collected: 04 March 2026
Analyte: Glucose
Result: 112 mg/L
Reference max: 140

Output:
{"sample_id": "SMP-20417", "collection_date": "2026-03-04", "analyte": "Glucose", "value": 112, "reference_max": 140, "unit": "mg/L", "status": "entered"}

### Example 2
Input:
Sample ID: Harbor Supply Co-881
Collected: 17 January 2026
Analyte: Lactate Dehydrogenase
Result: 1,250 U/L
Reference max: 1000

Output:
{"sample_id": "Harbor Supply Co-881", "collection_date": "2026-01-17", "analyte": "Lactate Dehydrogenase", "value": 1250, "reference_max": 1000, "unit": "U/L", "status": "flagged"}

### Example 3 (equal to limit)
Input:
Sample ID: BIO-55102
Collected: 2025-05-02
Analyte: Ferritin
Result: 300 ng/mL
Ref max: 300

Output:
{"sample_id": "BIO-55102", "collection_date": "2025-05-02", "analyte": "Ferritin", "value": 300, "reference_max": 300, "unit": "ng/mL", "status": "entered"}
