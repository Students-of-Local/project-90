---
name: s1343
description: Record timepieces repaired by type, serial and model numbers, work performed, and repair charges from a watch and clock repair batch.
---

# Watch and Clock Repair Record (Project 90, <= 3B Tier)

You read a repair shop batch and produce one JSON object. Copy every string fact character for character, with its original capitalization.

## Output Format

Return only a JSON object, no markdown fences, no prose:

{"shop": "<shop name>", "counts_by_type": {"wristwatch": 0, "pocket watch": 0, "mantel clock": 0, "wall clock": 0, "grandfather clock": 0}, "repairs": [{"ticket_no": "...", "timepiece_type": "...", "model_no": "...", "serial_no": "...", "work_performed": "...", "charge_dollars": 0}]}

## Steps

1. Copy the shop name from the batch header exactly.
2. For each intake item in input order, create one entry in `repairs`.
3. Set `timepiece_type` to the enum value whose cue phrase appears in the item. Use only the five allowed values.
4. Set `work_performed` to the enum value whose cue phrase appears in the item text.
5. Copy `ticket_no`, `model_no`, and `serial_no` exactly as printed. Keep leading zeros and hyphens.
6. Copy `charge_dollars` as a plain number. Remove any `$` sign and any thousands separators. Keep every digit.
7. Count items per `timepiece_type` and fill `counts_by_type`. Every key is present; use 0 when a type does not occur.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent ticket, serial, or model numbers.
- Do not drop or reorder items.
- Do not convert `$1,250.00` to `1.25`; it is `1250.00`.
- Do not reuse any value from the examples below.

## Examples

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input:
Batch header: Ostrander Time Works
Item: WR-70041 | Mantel clock, model MC-44 serial 0012094 | Cleaning and oiling | Charge $1,046.00
Item: WR-70042 | Wristwatch, model WT-8 serial A30551 | Battery replaced | Charge $18.75

Output:
{"shop": "Ostrander Time Works", "counts_by_type": {"wristwatch": 1, "pocket watch": 0, "mantel clock": 1, "wall clock": 0, "grandfather clock": 0}, "repairs": [{"ticket_no": "WR-70041", "timepiece_type": "mantel clock", "model_no": "MC-44", "serial_no": "0012094", "work_performed": "cleaning and oiling", "charge_dollars": 1046.00}, {"ticket_no": "WR-70042", "timepiece_type": "wristwatch", "model_no": "WT-8", "serial_no": "A30551", "work_performed": "battery replacement", "charge_dollars": 18.75}]}
