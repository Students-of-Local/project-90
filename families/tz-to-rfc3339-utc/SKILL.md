---
name: tz-to-rfc3339-utc
description: "Convert local wall-clock time + IANA zone to RFC 3339 UTC"
---

# tz-to-rfc3339-utc

- **Standard:** RFC 3339 + IANA Time Zone Database (RFC 3339; tzdata 2026f (tzdata==2026.6)) — https://www.iana.org/time-zones
- **Certification variant:** `structured`
- **Checker:** `families/tz-to-rfc3339-utc/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `local_datetime`
- `iana_zone`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/datetime/calc.py`](../../toolkits/datetime/calc.py) (operation `tz_to_rfc3339_utc`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "tz_to_rfc3339_utc", "args": {...}}`).

## Scope

Convert unambiguous local wall-clock datetimes with an IANA time zone (dense around DST transitions and fractional-hour offsets) to UTC YYYY-MM-DDTHH:MM:SSZ.
