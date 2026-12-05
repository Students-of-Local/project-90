---
name: s0831
description: Compare echocardiogram wall thickness and chamber sizes with standard adult ranges and flag each as low, normal or high.
---

# Echo Measurements vs Standards (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences. No other words.

{"study_id":"...","sex":"male","findings":[{"structure":"...","group":"wall","value_mm":0.0,"status":"normal"}],"abnormal_count":0,"pattern":"all_normal"}

- `study_id`: copy the Study ID character for character (keep capitals and dashes).
- `sex`: `male` or `female` (lowercase), from the report header.
- `findings`: one object per measurement line, in the SAME ORDER as the report. Never skip or reorder.
- `structure`: copy the name exactly: `IVSd`, `LVPWd`, `LVIDd`, `LVIDs`, `LA diameter`, `RV basal diameter`.
- `group`: `wall` for IVSd and LVPWd. `chamber` for LVIDd, LVIDs, LA diameter, RV basal diameter.
- `value_mm`: the value in millimetres (a number, not text).
- `status`: `low`, `normal` or `high` (rules below).
- `abnormal_count`: how many findings have status `low` or `high`.
- `pattern`: see step 6.

## Standard ranges (mm, both ends INCLUDED in normal)

| structure | male low-high | female low-high |
|---|---|---|
| IVSd | 6-10 | 6-9 |
| LVPWd | 6-10 | 6-9 |
| LVIDd | 42-58 | 38-52 |
| LVIDs | 25-40 | 22-35 |
| LA diameter | 30-40 | 27-38 |
| RV basal diameter | 25-41 | 25-41 |

Use ONLY this table. Ignore any other reference range printed in the report.

## Steps

1. Copy the Study ID and read the sex.
2. For each measurement line, in order, write the structure name.
3. Convert to mm. If the unit is `mm`, keep the number. If the unit is `cm`, move the decimal point one place right (0.9 cm = 9 mm, 3.6 cm = 36 mm, 4.9 cm = 49 mm). Units can differ from line to line.
4. Pick the table column for the patient's sex and compare:
   - `low` only if value_mm is BELOW the low end.
   - `high` only if value_mm is ABOVE the high end.
   - `normal` if value_mm equals either end or is between them. (Here `normal` means inside the table range, ends included, not a clinical judgment.)
5. Count findings that are `low` or `high` -> `abnormal_count`.
6. Set `pattern` by these exact rules:
   - `all_normal`: abnormal_count is 0.
   - `wall_only`: at least one abnormal finding, and every abnormal finding has group `wall`.
   - `chamber_only`: at least one abnormal finding, and every abnormal finding has group `chamber`.
   - `wall_and_chamber`: at least one abnormal `wall` finding AND at least one abnormal `chamber` finding.
7. Output the JSON only.

## Traps (Do Not Do These)

- Do not use the male column for a female patient or the reverse.
- Do not call a value at the exact limit abnormal (female IVSd 9 mm is `normal`; male LVIDd 58 is `normal`).
- Do not forget cm to mm: 0.9 cm is 9 mm, not 0.9.
- Do not drop normal measurements from `findings`.
- Do not write value_mm with a unit or in quotes.
- Do not add comments, diagnoses or extra keys.
- Do not wrap the output in ``` fences.

## Examples

### Example 1
Input:
Lakeview Heart Clinic - Transthoracic Echocardiogram
Study ID: ECHO-4471    Sex: Female    Age: 63
IVSd 11 mm
LVPWd 0.9 cm
LVIDd 49 mm
LVIDs 3.6 cm
LA diameter 41 mm
RV basal diameter 38 mm

Work: female column. IVSd 11 > 9 high. LVPWd 9 mm, inside 6-9 (end included) normal. LVIDd 49 inside 38-52 normal. LVIDs 36 > 35 high. LA 41 > 38 high. RV 38 normal. Abnormal = 3, wall and chamber both.

Output:
{"study_id":"ECHO-4471","sex":"female","findings":[{"structure":"IVSd","group":"wall","value_mm":11,"status":"high"},{"structure":"LVPWd","group":"wall","value_mm":9,"status":"normal"},{"structure":"LVIDd","group":"chamber","value_mm":49,"status":"normal"},{"structure":"LVIDs","group":"chamber","value_mm":36,"status":"high"},{"structure":"LA diameter","group":"chamber","value_mm":41,"status":"high"},{"structure":"RV basal diameter","group":"chamber","value_mm":38,"status":"normal"}],"abnormal_count":3,"pattern":"wall_and_chamber"}

### Example 2
Input:
Riverside Cardiology Group - Echo Report
Study ID: E-2093-B   Sex: Male
LVIDd 40 mm
IVSd 9 mm
LA diameter 3.4 cm

Work: male column. LVIDd 40 < 42 low. IVSd 9 inside 6-10 normal. LA 34 mm inside 30-40 normal. Abnormal = 1, chamber only.

Output:
{"study_id":"E-2093-B","sex":"male","findings":[{"structure":"LVIDd","group":"chamber","value_mm":40,"status":"low"},{"structure":"IVSd","group":"wall","value_mm":9,"status":"normal"},{"structure":"LA diameter","group":"chamber","value_mm":34,"status":"normal"}],"abnormal_count":1,"pattern":"chamber_only"}
