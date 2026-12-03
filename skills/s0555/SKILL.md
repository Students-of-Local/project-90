---
name: s0555
description: Identify spatial coordinates of a named survey point from GPS and remote-sensing data.
---

# Identify Spatial Coordinates (GPS and Remote Sensing)

## Output Format

Return one JSON object with exactly these keys, in this order, and no markdown fences:

{"point": "...", "latitude": 0.0, "longitude": 0.0, "datum": "...", "fix_quality": "...", "scene_id": "..."}

## Steps

1. Find the surveyed point identifier named in the request. Copy it exactly, with its original capitalization (example: P-07).
2. Find the GPS fix for that point. Copy the datum name exactly (example: WGS84).
3. Copy latitude and longitude as decimal degrees, keeping the sign (west longitude is negative). Round to 5 decimal places.
4. Set fix_quality: write `rtk_fixed` if the log says RTK fixed or fixed solution; `dgps` if it says DGPS or differential; `autonomous` if it says autonomous or standalone.
5. Copy the scene identifier exactly (example: SCN-4471).
6. Check that latitude is between -90 and 90 and longitude between -180 and 180.

## Traps (Do Not Do These)

- Do not swap latitude and longitude.
- Do not drop the minus sign on a western longitude.
- Do not change the case of point IDs or scene IDs (write `P-07`, never `p-07`).
- Do not add the scene source or satellite count to the output.

## Examples

### Example 1
Input: Survey log: point P-07 at Harbor Ridge Field, datum WGS84, lat 41.52837, lon -93.61204, RTK fixed, 14 satellites, scene SCN-4471 (drone).
Output:
{"point": "P-07", "latitude": 41.52837, "longitude": -93.61204, "datum": "WGS84", "fix_quality": "rtk_fixed", "scene_id": "SCN-4471"}
