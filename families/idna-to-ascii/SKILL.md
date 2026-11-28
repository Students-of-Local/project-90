---
name: idna-to-ascii
description: "Convert Unicode domains to IDNA2008 / UTS #46 A-labels (Punycode)"
---

# idna-to-ascii

- **Standard:** RFC 5891 (IDNA2008) + Unicode UTS #46 (RFC 5891; UTS #46 non-transitional; idna==3.20) — https://www.rfc-editor.org/rfc/rfc5891
- **Certification variant:** `structured`
- **Checker:** `families/idna-to-ascii/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `domain`
- `uts46_mode`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `idna_to_ascii`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "idna_to_ascii", "args": {...}}`).

## Scope

Convert multilingual internationalized domain names to lowercase ASCII A-labels (xn--...) under IDNA2008 + UTS #46 non-transitional mode (preserving ß/ς as Punycode), or flag disallowed code points.
