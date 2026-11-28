---
name: isbn-10-13-convert
description: "Validate and convert between ISBN-10 and ISBN-13 (ISO 2108)"
---

# isbn-10-13-convert

- **Standard:** ISO 2108:2017 (2017) — https://www.iso.org/standard/65483.html
- **Certification variant:** `structured`
- **Checker:** `families/isbn-10-13-convert/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `isbn_text`
- `output_mode`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `isbn_convert`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "isbn_convert", "args": {...}}`).

## Scope

Validate hyphenated or bare ISBN-10 and ISBN-13 (978/979 prefixes) via mod-11 (X) and mod-10 check digits and convert between unhyphenated forms (979 -> isbn10: null).
