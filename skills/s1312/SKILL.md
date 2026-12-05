---
name: s1312
description: Summarize a medical equipment service log into a device maintenance record.
---

# Medical Equipment Maintenance Record (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"device_id": "...", "maintenance_count": 0, "repair_count": 0, "update_count": 0, "total_repair_cost": 0, "latest_service_date": "YYYY-MM-DD", "open_updates": ["..."]}

No markdown fences. No prose before or after.

## Steps

1. Read the device asset tag. Copy it character for character, original capitalization and hyphens included (`MED-0817` stays `MED-0817`).
2. Go through every log line. Classify each as exactly one kind:
   - maintenance: preventive maintenance, PM, calibration, inspection.
   - repair: repair, replaced, fixed.
   - update: firmware, software update, safety recall, required update.
3. Count each kind. Count every line, including lines with cost 0 and lines still open.
4. Sum the cost of repair lines only. Write the sum as a plain number with no `$` and no commas. Drop thousands separators but keep every digit (`1,234.50` becomes `1234.5`). A line with no stated cost adds 0.
5. latest_service_date is the latest date among ALL lines, any kind, written `YYYY-MM-DD`.
6. open_updates lists the description of each update line whose status is open (pending, open, not yet), in log order, copied exactly. An update line that is done or completed is not listed.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization or punctuation of the device tag or descriptions.
- Do not write costs with `$` or thousands commas.
- Do not count a completed update in open_updates.
- Do not treat a calibration as a repair.
- Do not invent fields.

## Examples

### Example 1
Input:
Device: MED-0817
2025-01-10 | Quarterly PM and calibration check | done | cost 0
2025-03-02 | Replaced infusion pump motor | done | cost 1,412.50
2025-04-18 | Firmware 4.2 safety recall | open | cost 0
Output:
{"device_id": "MED-0817", "maintenance_count": 1, "repair_count": 1, "update_count": 1, "total_repair_cost": 1412.5, "latest_service_date": "2025-04-18", "open_updates": ["Firmware 4.2 safety recall"]}

### Example 2
Input:
Device: Harbor Supply Co unit HS-22
2024-11-05 | Inspection | done | cost 0
2024-12-01 | Software update 3.1 | completed | cost 0
Output:
{"device_id": "HS-22", "maintenance_count": 1, "repair_count": 0, "update_count": 1, "total_repair_cost": 0, "latest_service_date": "2024-12-01", "open_updates": []}
