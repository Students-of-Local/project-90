---
name: s1418
description: Record machine malfunction details from a synthetic/glass-fiber maintenance shift log into a fixed JSON record list.
---

# Record Machine Malfunctions (Project 90, <= 3B Tier)

Read the maintenance shift log. For every log entry, output one record in the same order. Do not filter, sort, or merge entries.

## Output Format

Output only this JSON object. No markdown fences. No extra prose.

```json
{"records":[{"work_order":"...","machine_id":"...","line":"...","reported_at":"...","symptom":"...","cause_category":"...","downtime_min":0,"action_taken":"...","status":"..."}]}
```

If the input has no entries, output `{"records":[]}`.

## Steps

1. Copy `work_order`, `machine_id`, `line`, `symptom`, and `action_taken` character for character from the current input. Keep original capitalization and punctuation. Do not add quotes or periods.
2. Copy `reported_at` exactly as the input date-time, in `YYYY-MM-DDTHH:MM:SSZ` form.
3. Set `cause_category` by the cause code prefix before the hyphen:
   - `MECH` -> `mechanical`
   - `ELEC` -> `electrical`
   - `SENS` -> `sensor`
   - `FEED` -> `material_feed`
   - `OPER` -> `operator`
   - anything else -> `unknown`
4. Set `downtime_min` to the whole minutes stated. Remove commas but keep every digit: `1,200` becomes `1200`. Output an integer, not a string.
5. Set `status` to exactly one of `open`, `monitoring`, `closed`, using the cue in the input: `open`/`awaiting repair` -> `open`; `monitoring`/`watch` -> `monitoring`; `closed`/`repaired` -> `closed`.
6. Keep input order. Do not invent values. If a fact is absent, emit `0` for downtime and an empty list only when there are no entries.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not copy any name, ID, or number from the example below.
- Do not change capitalization of copied strings.
- Do not output `cause_code`; output only `cause_category`.
- Do not use a float for `downtime_min`.

## Examples

### Example 1

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)

Input:
```
Northwind Polymer Works - Maintenance Shift Log
WO 4471 / M-12 / L4 / 2026-03-14T09:30:00Z / heater band slipping / MECH-12 / 47 min / adjusted tension / open
```

Output:
```json
{"records":[{"work_order":"4471","machine_id":"M-12","line":"L4","reported_at":"2026-03-14T09:30:00Z","symptom":"heater band slipping","cause_category":"mechanical","downtime_min":47,"action_taken":"adjusted tension","status":"open"}]}
```
