---
name: icao9303-mrz-check
description: "Parse and verify ICAO Doc 9303 TD3/TD1 MRZ fields and check digits"
---

# icao9303-mrz-check

- **Standard:** ICAO Doc 9303 Machine Readable Travel Documents (Eighth Edition, 2021 (Parts 3, 4, 5)) — https://www.icao.int/sites/default/files/publications/DocSeries/9303_p3_cons_en.pdf
- **Certification variant:** `structured`
- **Checker:** `families/icao9303-mrz-check/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `format`
- `mrz_lines`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `mrz_check`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "mrz_check", "args": {...}}`).

## Scope

Parse synthetic TD3 (2x44) and TD1 (3x30) Machine Readable Zone lines (including OCR O/0 and I/1 confusions in strictly typed positions) and verify per-field and composite 7-3-1 mod-10 check digits per ICAO Doc 9303 Part 3 §4.9 (8th ed., 2021). Synthetic Utopia ('UTO') identities only.
