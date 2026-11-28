---
name: iban-normalize-validate
description: "Normalize print-form IBAN to electronic format and validate mod-97 + registry structure"
---

# iban-normalize-validate

- **Standard:** ISO 13616-1:2020 (2020) — https://www.iso.org/standard/81090.html
- **Certification variant:** `structured`
- **Checker:** `families/iban-normalize-validate/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `iban_text`
- `format_mode`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `iban_validate`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "iban_validate", "args": {...}}`).

## Scope

Normalize messy wire-instruction IBANs into uppercase electronic format, extract ISO country code, and validate ISO/IEC 7064 MOD 97-10 plus per-country length/BBAN structure via schwifty.
