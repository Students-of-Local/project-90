---
name: s1346
description: Locate the tower site where work is to be performed from a work-order packet, reporting site ID, coordinates, height and access note.
---

# Locate Tower Sites (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"order_number": "...", "site_id": "...", "latitude": 0.0, "longitude": 0.0, "tower_height_ft": 0, "access_note": "...", "work_type": "..."}

No markdown fences. No prose.

## Steps

1. Find the work order number (copy it exactly, prefix included).
2. Find the work type and map it: install/new antenna -> antenna_install; repair/fault -> antenna_repair; replace/feedline -> line_replacement; inspect/survey -> inspection.
3. Find the site record for the work (site ID, latitude, longitude, tower height, access note).
4. Copy the site ID and access note character for character, keeping original capitalization.
5. Copy latitude and longitude as decimal numbers exactly as written.
6. Write tower height as a whole integer in feet. Remove any thousands separators, keeping every digit.
7. Check the JSON before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of site IDs or access notes.
- Do not round coordinates.
- Do not invent a site that is not in the packet.

## Examples

### Example 1
Input: Work order WO-40217 (new antenna install). Site TS-0912-B at 41.2387, -95.9341, tower 180 ft. Access: Gate code at east fence.
Output:
{"order_number": "WO-40217", "site_id": "TS-0912-B", "latitude": 41.2387, "longitude": -95.9341, "tower_height_ft": 180, "access_note": "Gate code at east fence", "work_type": "antenna_install"}
