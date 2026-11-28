---
name: ndc-10-to-11
description: "Convert 10-digit hyphenated FDA NDCs to 11-digit 5-4-2 billing format"
---

# ndc-10-to-11

- **Standard:** FDA Format of the National Drug Code (openFDA NDC Directory 2026-11-27) — https://www.fda.gov/drugs/drug-approvals-and-databases/national-drug-code-directory
- **Certification variant:** `structured`
- **Checker:** `families/ndc-10-to-11/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `hyphenated_ndc10`
- `output_format`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/codes-lookup/calc.py`](../../toolkits/codes-lookup/calc.py) (operation `ndc_10_to_11`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "ndc_10_to_11", "args": {...}}`).

## Scope

Convert real FDA 10-digit hyphenated NDCs (4-4-2, 5-3-2, 5-4-1) into 11-digit 5-4-2 HIPAA/NCPDP format by zero-padding the short segment; send back unhyphenated 10-digit inputs. Note: FR 2026-04368 moves NDCs to 12 digits effective 2033-03-07.
