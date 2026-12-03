---
name: s1343
description: Record timepiece type, model and serial numbers, work performed, and repair charges from a watch and clock repair shop log.
---

# Watch and Clock Repair Records (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"shop_name": "<shop name>", "repairs": [{"timepiece_type": "<type>", "model_number": "<model>", "serial_number": "<serial>", "work_performed": "<work>", "charge_dollars": <number>}]}

## Steps

1. Copy the shop name exactly, with its original capitalization.
2. For each repair line in the log, create one object in `repairs`, in the order the lines appear.
3. Set `timepiece_type` to the enum value whose rule matches the item: pocket watch, wristwatch, wall clock, mantel clock, or alarm clock.
4. Copy `model_number` and `serial_number` exactly as written, keeping original capitalization and punctuation.
5. Set `work_performed` to the enum value whose rule matches the work: cleaning and oiling, mainspring replacement, crystal replacement, battery replacement, or movement overhaul.
6. Set `charge_dollars` to the charge as a plain number. Remove any dollar sign and thousands separators; keep every digit. `1,250.00` becomes `1250.00`.
7. Check that every repair line is present exactly once and that the JSON parses.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop a digit when removing a comma: `233,000` becomes `233000`.
- Do not change the case of names or serial numbers; `SN88213` stays `SN88213`.
- A "watch" with no pocket or wrist qualifier counts as wristwatch.
- Do not add repairs that are not in the log.

## Examples

### Example 1
Input: Log for Lindqvist Time Works. Pocket watch model PW-4410 serial SN88213, mainspring replaced, charge $85.00.
Output:
{"shop_name": "Lindqvist Time Works", "repairs": [{"timepiece_type": "pocket watch", "model_number": "PW-4410", "serial_number": "SN88213", "work_performed": "mainspring replacement", "charge_dollars": 85.00}]}

### Example 2
Input: Harbor Supply Co log. Wall clock model WC-220 serial 7741-B, cleaned and oiled, charge $1,240.50.
Output:
{"shop_name": "Harbor Supply Co", "repairs": [{"timepiece_type": "wall clock", "model_number": "WC-220", "serial_number": "7741-B", "work_performed": "cleaning and oiling", "charge_dollars": 1240.50}]}
