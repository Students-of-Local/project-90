---
name: icd10cm-code-validate
description: "Normalize and validate ICD-10-CM codes and billable status (FY2027)"
---

# icd10cm-code-validate

- **Standard:** ICD-10-CM Official Code Descriptions and Order File (FY2027 (effective 2026-10-01; 98,403 codes)) — https://www.cms.gov/medicare/coding-billing/icd-10-codes
- **Certification variant:** `structured`
- **Checker:** `families/icd10cm-code-validate/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `code_text`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/codes-lookup/calc.py`](../../toolkits/codes-lookup/calc.py) (operation `icd10cm_validate`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "icd10cm_validate", "args": {...}}`).

## Scope

Normalize loose ICD-10-CM code strings (missing dots, lowercase, spacing) and determine exact validity and billable (leaf vs category header) status against CMS/CDC ICD-10-CM FY2027 order file (effective 2026-10-01). Clinical code assignment from notes is out of scope.
