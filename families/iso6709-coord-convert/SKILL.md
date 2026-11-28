---
name: iso6709-coord-convert
description: "Convert DMS and DDM geographic coordinates to signed decimal degrees"
---

# iso6709-coord-convert

- **Standard:** ISO 6709:2022 Standard representation of geographic point location by coordinates (2022) — https://www.iso.org/standard/75147.html
- **Certification variant:** `structured`
- **Checker:** `families/iso6709-coord-convert/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `coord_text`
- `precision_dp`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `iso6709_coord_convert`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "iso6709_coord_convert", "args": {...}}`).

## Scope

Convert degrees-minutes-seconds (DMS) and degree-decimal-minute (DDM) coordinate strings into signed decimal degrees {lat, lon} rounded to 6 decimal places per ISO 6709 hemisphere signs.
