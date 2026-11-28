---
name: incoterms-code-extract
description: "Extract Incoterms 2020 rule code and named place from purchase-order prose"
---

# incoterms-code-extract

- **Standard:** Incoterms 2020 (ICC — 11 public three-letter codes) (Incoterms 2020 (ICC Pub. 723E; 11 public rule identifiers)) — https://iccwbo.org/business-solutions/incoterms-rules/
- **Certification variant:** `messy`
- **Checker:** `families/incoterms-code-extract/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `po_text`
- `place_clause`

## Model Role

Extracting spelled-out Incoterms 2020 rules and named delivery locations from unstructured commercial purchase-order prose.

## Scope

Extract one of the 11 public ICC Incoterms 2020 three-letter rule codes (from explicit code or spelled-out rule name in PO prose) and the grounded named place/port, or send back if place_clause is absent. Risk allocation and copyrighted ICC rule text are out of scope.
