---
name: lei-validate-extract
description: "Extract and validate Legal Entity Identifiers (ISO 17442)"
---

# lei-validate-extract

- **Standard:** ISO 17442-1:2020 (2020) — https://www.iso.org/standard/78829.html
- **Certification variant:** `structured`
- **Checker:** `families/lei-validate-extract/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `counterparty_text`
- `validation_mode`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `lei_validate`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "lei_validate", "args": {...}}`).

## Scope

Extract 20-char LEIs from counterparty records (sourced from real GLEIF CC0 active LEIs plus corrupted check-digit cases) and validate ISO/IEC 7064 MOD 97-10.
