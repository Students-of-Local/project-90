---
name: s0831
description: Compare echocardiogram heart wall thickness and chamber size measurements to the reference standards and report which are below, within or above range.
---

# Echo Measurements vs Standards (Project 90, <= 3B Tier)

Input: an echocardiogram report (any layout) with measured values and reference standards (a low and a high limit).
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"findings":[{"label":"IVSd","kind":"wall_thickness","status":"above_range"}],"abnormal_count":1,"overall":"abnormal_found"}

- `findings`: one object per measurement, in the order the report lists the measurements.
- `label`: the parameter name copied character for character (keep capitals, e.g. `Left Atrium Diameter`, `LVIDd`). No unit.
- `kind`: `wall_thickness` or `chamber_size` (rules below).
- `status`: exactly one of `below_range`, `within_range`, `above_range` (rules below).
- `abnormal_count`: a whole number = how many findings are NOT `within_range`.
- `overall`: `abnormal_found` if abnormal_count is 1 or more, else `all_within_range`.

## Steps

1. List every measurement row that has a measured value AND a reference standard with two limits (low and high). Keep report order.
   - The standard may be in the same row (`6 - 10`, `6-10 mm`, `6.0 to 10.0`, `(6-10)`), or in a separate "Reference standards" table. Then find the same parameter there and use its low and high.
   - Use the label as written in the measurement row.
2. Take the CURRENT value. Ignore columns named Prior, Previous, Baseline, Z-score, % change. Ignore flags such as H, L, (abnormal), "WNL" and any comment text: decide yourself.
3. Drop units (`13 mm` -> 13, `3.0 cm` -> 3.0). Do NOT convert units: the value and its range are in the same unit. Keep decimals as written.
4. Decide status by comparing the value to low and high:
   - value < low -> `below_range`
   - value > high -> `above_range`
   - otherwise -> `within_range`. NOTE: a value EQUAL to the low or to the high limit is `within_range` (limits are included).
5. Decide kind:
   - `wall_thickness`: thickness of a wall: septum (IVS, IVSd, Septum), posterior wall (LVPW, LVPWd), or anything under a "Wall thickness" heading.
   - `chamber_size`: a diameter/size of a ventricle, atrium or aortic root (LVIDd, LVIDs, LA, RV, Aortic Root), or anything under "Chamber dimensions" / "Chamber size".
   - Not-a-measurement lines (ejection fraction without a range, heart rate, valve notes) are skipped.
6. Count the findings that are not `within_range`; set abnormal_count and overall.
7. Check: findings count = number of measurements; every label appears in the report exactly as you wrote it; no fences.

## Traps (Do Not Do These)

- Do not use the Prior study value.
- Do not treat a value equal to a limit as abnormal.
- Do not compare a value to the wrong row's range; match by parameter name.
- Do not reorder, merge, or drop measurements. Do not add other keys.
- Do not write numbers as text: abnormal_count is `2`, not `"2"`.
- Do not change label capitalization or add units/colons to it.

## Examples

### Example 1
Input:
```
ECHOCARDIOGRAM REPORT   Patient ID P-2231   Study 2025-03-04
Wall thickness (mm)
Parameter | Current | Prior | Reference
IVSd | 13 | 11 | 6 - 10
LVPWd | 9 | 9 | 6 - 10
Chamber dimensions (mm)
LVIDd | 52 | 50 | 39 - 59
Left Atrium Diameter | 45 | 41 | 27 - 38
EF 58% (visual estimate)
```
Output:
{"findings":[{"label":"IVSd","kind":"wall_thickness","status":"above_range"},{"label":"LVPWd","kind":"wall_thickness","status":"within_range"},{"label":"LVIDd","kind":"chamber_size","status":"within_range"},{"label":"Left Atrium Diameter","kind":"chamber_size","status":"above_range"}],"abnormal_count":2,"overall":"abnormal_found"}

### Example 2 (separate standards table, cm, value at a limit)
Input:
```
Findings: Septum 1.0 cm. LVIDs 1.9 cm. Aortic Root 3.1 cm. Septum is a wall thickness; LVIDs and Aortic Root are chamber sizes.
Reference standards (cm): Septum 0.6-1.0; LVIDs 2.2-4.0; Aortic Root 2.0-3.7
```
Output:
{"findings":[{"label":"Septum","kind":"wall_thickness","status":"within_range"},{"label":"LVIDs","kind":"chamber_size","status":"below_range"},{"label":"Aortic Root","kind":"chamber_size","status":"within_range"}],"abnormal_count":1,"overall":"abnormal_found"}

### Example 3 (all normal)
Input: `Posterior wall 8 mm (ref 6-10); LV diastolic diameter 48 mm (ref 39-59)`
Output:
{"findings":[{"label":"Posterior wall","kind":"wall_thickness","status":"within_range"},{"label":"LV diastolic diameter","kind":"chamber_size","status":"within_range"}],"abnormal_count":0,"overall":"all_within_range"}
