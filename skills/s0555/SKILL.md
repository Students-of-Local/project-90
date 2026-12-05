---
name: s0555
description: Identify the spatial coordinates of a survey point from GPS / remote-sensing records, normalized to signed decimal degrees with datum and fix quality.
---

# Identify Spatial Coordinates (GPS / Remote Sensing)

## Output Format

Return ONLY a JSON object with exactly these keys, in this order:

{"point_id": "...", "latitude": 0.0, "longitude": 0.0, "datum": "...", "fix_quality": "...", "altitude_m": 0.0}

No markdown fences. No prose.

## Steps

1. Read the record. Find the point identifier, the coordinate format, the raw latitude and longitude, the hemisphere letters, the datum, the fix quality and the altitude.
2. Copy `point_id` exactly as written, including capitals and spaces. Do not shorten it.
3. Convert latitude to signed decimal degrees:
   - If the format is decimal degrees, the value is the raw number.
   - If the format is DMS, the value is degrees + minutes/60 + seconds/3600 when the record gives minutes and seconds as separate numbers.
   - If hemisphere is S, make latitude negative. If hemisphere is N, keep it positive.
4. Convert longitude the same way. If hemisphere is W, make longitude negative. If hemisphere is E, keep it positive.
5. Set `datum` to one of: WGS84, NAD83, ETRS89, OTHER. Write WGS84 for "WGS 84". Write NAD83 for "NAD 83".
6. Set `fix_quality` to one of: rtk_fixed, dgps, autonomous, float, unknown. "fixed" means rtk_fixed. "single" means autonomous.
7. Copy `altitude_m` as a number in metres.
8. Check: latitude is between -90 and 90; longitude is between -180 and 180; all keys are present; no extra keys.

## Traps (Do Not Do These)

- Do not drop the minus sign for S or W hemispheres.
- Do not convert a DMS value with only degrees and minutes by dividing by 3600 incorrectly; minutes/60 is the rule.
- Do not rename `point_id` (e.g. do not change `Plot 7 NE Corner` to `Plot7`).
- Do not output the string "30"; numbers are JSON numbers.

## Examples

### Example 1
Input: Point FP-0412, decimal degrees, 41.8781 N, 93.0977 W, datum WGS 84, RTK fixed, altitude 262.4 m.
Output:
{"point_id": "FP-0412", "latitude": 41.8781, "longitude": -93.0977, "datum": "WGS84", "fix_quality": "rtk_fixed", "altitude_m": 262.4}

### Example 2
Input: Plot 7 NE Corner, DMS 34 deg 0 min 0 sec N, 118 deg 0 min 0 sec W, NAD 83, DGPS, altitude 71.9 m.
Output:
{"point_id": "Plot 7 NE Corner", "latitude": 34.0, "longitude": -118.0, "datum": "NAD83", "fix_quality": "dgps", "altitude_m": 71.9}
