---
name: s1335
description: Keep records of audiovisual work orders and test and maintenance reports as one structured record.
---

# Keep Records of Work Orders and Test and Maintenance Reports (Project 90, <= 3B Tier)

## Output Format

Output one JSON object with exactly these keys, in this order, and nothing else (no fences, no prose):

{"work_order_id": "...", "site": "...", "equipment": "...", "service_type": "...", "test_result": "...", "readings": [{"parameter": "...", "value": 0, "unit": "..."}], "maintenance_items": ["..."]}

## Steps

1. Read the work-order packet.
2. Copy `work_order_id`, `site` and `equipment` exactly as printed, with original capitalization and any prefix or suffix.
3. Set `service_type` to one of: installation, repair, maintenance, test. Use the cue words: installed/installation, repaired/repair, serviced/maintenance, tested/test only.
4. Set `test_result` to pass or fail from the overall test outcome (passed = pass, failed = fail).
5. List every measured reading in the order given. Copy each parameter name and unit exactly. Write each value as a plain number; drop thousands separators, keeping every digit.
6. List every maintenance action in the order given, copied exactly.
7. Output the JSON object. Do not add keys.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names or units.
- Do not drop digits when removing thousands separators: `1,420` becomes `1420`.
- Do not invent readings or maintenance items that are not in the packet.

## Examples

### Example 1
Input: Work order WO-40721 at Harbor Supply Co. Projector PJ-220 maintenance completed. Test passed. Lamp hours 1,420 h. Audio level 82.5 dB. Cleaned air filter. Replaced lamp cooling fan.
Output:
{"work_order_id": "WO-40721", "site": "Harbor Supply Co", "equipment": "Projector PJ-220", "service_type": "maintenance", "test_result": "pass", "readings": [{"parameter": "Lamp hours", "value": 1420, "unit": "h"}, {"parameter": "Audio level", "value": 82.5, "unit": "dB"}], "maintenance_items": ["Cleaned air filter", "Replaced lamp cooling fan"]}
