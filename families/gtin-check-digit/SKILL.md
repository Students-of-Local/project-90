---
name: gtin-check-digit
description: "Validate and compute GS1 GTIN-8/12/13/14 check digits"
---

# gtin-check-digit

- **Standard:** GS1 General Specifications (v26.0.0 (Jan 2026)) — https://ref.gs1.org/standards/genspecs/
- **Certification variant:** `structured`
- **Checker:** `families/gtin-check-digit/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `barcode`
- `barcode_type`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `gtin_check`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "gtin_check", "args": {...}}`).

## Scope

Validate UPC-A, EAN-13, GTIN-8, and GTIN-14 barcodes using the GS1 mod-10 weighted algorithm and emit normalized 14-digit GTIN-14 with computed check digit.
