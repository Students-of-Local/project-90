---
name: s1468
description: Build a structured working-hours or vehicle service/repair status log from source records, with totals.
---

# Maintain Working-Hours or Service/Repair Status Logs (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object, no markdown fences, no prose:

{"driver": "<driver name>", "vehicle": "<vehicle unit>", "log_kind": "hours" or "service", "entries": [{"date": "YYYY-MM-DD", "label": "<label>", "hours": <number>, "status": "<status>"}], "total_hours": <number>}

## Steps

1. Read the input. Identify the driver name, the vehicle unit label, and whether the log is an hours log or a service/repair log.
2. Copy the driver name and vehicle label character for character, keeping capitalization and any prefix such as `Unit`.
3. For each entry row, copy the date as YYYY-MM-DD, the label exactly as written, the hours as a number, and map the status to one allowed value.
4. Status mapping: `driving` -> driving; `on-duty`/`on duty` -> on_duty; `off-duty`/`off duty`/`rest` -> off_duty; `completed`/`done`/`closed` -> completed; `pending`/`open`/`awaiting` -> pending.
5. Remove thousands separators but keep every digit (`1,250` becomes `1250`).
6. Keep every entry in the input order. Do not drop, merge or reorder entries.
7. `total_hours` is the sum of all entry hours, rounded to 2 decimals.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent entries, names or units that are not in the input.
- Do not change capitalization of names or labels.
- Do not drop digits when removing commas.
- Do not use any status outside the allowed set.

## Examples

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer).

Input:
Driver: Ilse Varga. Unit TR-2201. Hours of service log.
2026-03-02 | Morning run | 4.5 | driving
2026-03-02 | Loading | 1 | on-duty

Output:
{"driver": "Ilse Varga", "vehicle": "Unit TR-2201", "log_kind": "hours", "entries": [{"date": "2026-03-02", "label": "Morning run", "hours": 4.5, "status": "driving"}, {"date": "2026-03-02", "label": "Loading", "hours": 1.0, "status": "on_duty"}], "total_hours": 5.5}
