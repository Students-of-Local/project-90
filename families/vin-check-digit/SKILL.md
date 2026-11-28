---
name: vin-check-digit
description: "Validate North American VIN check digits (49 CFR §565.15)"
---

# vin-check-digit

- **Standard:** 49 CFR Part 565 (eCFR up to date 2026-11-25) — https://www.ecfr.gov/current/title-49/subtitle-B/chapter-V/part-565
- **Certification variant:** `structured`
- **Checker:** `families/vin-check-digit/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `vin`
- `region`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `vin_check`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "vin_check", "args": {...}}`).

## Scope

Compute and validate the 9th-position VIN check digit under 49 CFR §565.15 transliteration and weights, flagging forbidden I/O/Q characters (North American scope; model year not graded).
