---
name: pan-luhn-validate-mask
description: "Validate synthetic PAN Luhn check digit and apply PCI DSS first-6/last-4 mask"
---

# pan-luhn-validate-mask

- **Standard:** ISO/IEC 7812-1:2017 (2017) — https://www.iso.org/standard/70484.html
- **Certification variant:** `structured`
- **Checker:** `families/pan-luhn-validate-mask/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `card_text`
- `mask_policy`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `pan_luhn_mask`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "pan_luhn_mask", "args": {...}}`).

## Scope

Validate synthetic card numbers via ISO/IEC 7812 Luhn mod-10 and emit PCI DSS v4.0.1 Req 3.4.1 masked strings (first 6 + * + last 4).
