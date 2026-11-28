---
name: issn-check-digit
description: "Normalize and validate serial ISSN check digits (ISO 3297)"
---

# issn-check-digit

- **Standard:** ISO 3297:2022 (2022) — https://www.iso.org/standard/84536.html
- **Certification variant:** `structured`
- **Checker:** `families/issn-check-digit/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `issn_text`
- `normalize_format`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `issn_check`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "issn_check", "args": {...}}`).

## Scope

Clean print noise from journal ISSNs, normalize to NNNN-NNNC (uppercase X), and validate ISO 3297 Annex A mod-11 check digits.
