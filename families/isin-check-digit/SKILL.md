---
name: isin-check-digit
description: "Compute and validate ISO 6166 ISIN check digits"
---

# isin-check-digit

- **Standard:** ISO 6166:2021 (2021) — https://www.iso.org/standard/78502.html
- **Certification variant:** `structured`
- **Checker:** `families/isin-check-digit/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `isin_text`
- `input_kind`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `isin_check`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "isin_check", "args": {...}}`).

## Scope

Validate 12-char ISINs or compute the check digit for 11-char ISIN bodies via ISO 6166 letter expansion + Luhn (synthetic NSINs only; no CUSIP data).
