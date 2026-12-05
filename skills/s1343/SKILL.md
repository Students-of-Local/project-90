---
name: s1343
description: Record timepieces repaired, serial and model numbers, work performed, and repair charges from a repair shop log.
---

# Watch and Clock Repair Record (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly two keys, `total_repairs` and `repairs`. No markdown fences, no prose.

```
{"total_repairs": <integer>, "repairs": [{"item_type": ..., "serial_number": ..., "model_number": ..., "work_performed": ..., "charge_dollars": ...}]}
```

## Steps

1. Read every repair line in the log. Each repair is one entry in `repairs`, in the order it appears.
2. For each repair, copy the serial number and model number exactly as printed, with the same capitalization and hyphens.
3. Pick `item_type` from: wristwatch, pocket watch, wall clock, mantel clock, alarm clock.
4. Pick `work_performed` from: movement cleaning, mainspring replacement, crystal replacement, battery replacement, regulation, gasket replacement.
5. Write `charge_dollars` as a plain number, for example `45.00` becomes `45`. Remove any dollar sign and any thousands comma. Keep every digit: `1,250.00` becomes `1250`.
6. Set `total_repairs` to the number of entries in `repairs`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not copy serial or model numbers with different capitalization.
- Do not drop digits when removing commas: each comma stands for three digits.
- Do not invent repairs or fields that are not in the log.

## Examples

### Example 1
Input:
Harbor Timepiece Works repair log
- wristwatch, serial SN-44817-QX, model MK-220, battery replacement, charge $22.50
- mantel clock, serial SN-90231-AB, model HR-17, movement cleaning, charge $85.00

Output:
{"total_repairs": 2, "repairs": [{"item_type": "wristwatch", "serial_number": "SN-44817-QX", "model_number": "MK-220", "work_performed": "battery replacement", "charge_dollars": 22.5}, {"item_type": "mantel clock", "serial_number": "SN-90231-AB", "model_number": "HR-17", "work_performed": "movement cleaning", "charge_dollars": 85}]}
