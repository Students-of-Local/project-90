---
name: toolkit-datetime
description: "Deterministic ISO week-date, IANA timezone-to-UTC, HTTP IMF-fixdate, RFC 3339 repair, and RFC 5545 RRULE expansion across 5 calendar/time families."
---

# Date, Time & Recurrence Calculator Toolkit

## Role of the Model (Routing Only)

These **5 operations** are 100% deterministically solvable by code (`llm_needed: false`).
Do **not** compute check digits, offsets, or table lookups in prose. Your ONLY job when invoked on messy input is:

1. **Detector-first send-back:** If any required input is absent, return exact v2 send-back JSON:
   ```json
   {"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
   ```
2. **Route & extract arguments:** Otherwise emit a single JSON tool call (no markdown fences):
   ```json
   {"op": "<operation_name>", "args": { ... }}
   ```
3. The deterministic toolkit executes `toolkits/datetime/calc.py --call '<json>'` and `toolkits/datetime/check.py` verifies the result.

## Operations (5)

| Operation (`op`) | Family | Required `args` Fields |
| --- | --- | --- |
| `iso_week_date` | `iso-week-date` | `calendar_date`, `date_order` |
| `tz_to_rfc3339_utc` | `tz-to-rfc3339-utc` | `local_datetime`, `iana_zone` |
| `http_date_imf_fixdate` | `http-date-imf-fixdate` | `local_timestamp`, `utc_offset` |
| `rfc3339_validate_repair` | `rfc3339-validate-repair` | `raw_timestamp`, `preserve_offset` |
| `ics_rrule_expand` | `ics-rrule-expand` | `dtstart`, `rrule`, `count` |

## Setup & CLI

```sh
./toolkits/setup.sh
.venv/bin/python toolkits/datetime/calc.py --list-ops
.venv/bin/python toolkits/datetime/calc.py --call '{"op": "iso_week_date", "args": {}}'
```
