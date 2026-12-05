---
name: s1312
description: Keep a structured record of maintenance, repair, and required-update events for one piece of medical equipment.
---

# Medical Equipment Maintenance Records (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"asset_tag": "...", "model": "...", "records": [{"date": "YYYY-MM-DD", "kind": "maintenance|repair|update", "description": "...", "cost_usd": 0}]}

## Steps

1. Copy asset_tag and model exactly as written, keeping original capitalization and any prefix.
2. For each service event in the log, in the order given, make one record.
3. Date: write it as YYYY-MM-DD with four-digit year, two-digit month and day.
4. kind: pick exactly one of maintenance, repair, update using the rules below.
5. description: copy the short description from the log, without the date.
6. cost_usd: the stated amount as a plain number with no $ or commas. Write 0 if no cost is stated.
7. Remove thousands separators: 1,450.50 becomes 1450.5 and 233,000 becomes 233000.

## kind rules

- update: the entry is a firmware or software update, a patch, or a required update.
- repair: the entry replaced, fixed, or corrected a fault.
- maintenance: preventive work such as calibration, inspection, or PM. Use this for anything that is neither a repair nor an update.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop any event from the log.
- Do not change the order of events.
- Do not add a record that is not in the log.
- Do not write costs with commas or a dollar sign.

## Examples

### Example 1
Input:
Asset MX-2214, model Lumen 400.
2025-01-09: quarterly calibration, no charge.
2025-03-22: replaced detector board, cost 1,450.50.

Output:
{"asset_tag": "MX-2214", "model": "Lumen 400", "records": [{"date": "2025-01-09", "kind": "maintenance", "description": "quarterly calibration", "cost_usd": 0}, {"date": "2025-03-22", "kind": "repair", "description": "replaced detector board", "cost_usd": 1450.5}]}

### Example 2
Input:
Asset Kestrel-07, model Vantage Pro.
2025-06-30: firmware 2.0.3 required update.

Output:
{"asset_tag": "Kestrel-07", "model": "Vantage Pro", "records": [{"date": "2025-06-30", "kind": "update", "description": "firmware 2.0.3 required update", "cost_usd": 0}]}
