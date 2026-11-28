---
name: iso8601-duration
description: "Normalize prose durations to canonical ISO 8601 / RFC 3339 duration"
---

# iso8601-duration

- **Standard:** ISO 8601-1:2019 (2019) — https://www.iso.org/standard/70907.html
- **Certification variant:** `messy`
- **Checker:** `families/iso8601-duration/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `duration_text`
- `unit_policy`

## Model Role

Converts English word and fractional durations ("two and a half days") into exact canonical ISO 8601 durations.

## Scope

Convert prose durations (including fractional English words and overflowing minutes/hours) into canonical ISO 8601 durations (largest units, no zero components; years/months nominal).
