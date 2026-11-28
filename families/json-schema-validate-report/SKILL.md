---
name: json-schema-validate-report
description: "Validate JSON instance against JSON Schema 2020-12 and report failing JSON Pointers"
---

# json-schema-validate-report

- **Standard:** JSON Schema Draft 2020-12 (2020-12 (jsonschema==4.26.0)) — https://json-schema.org/draft/2020-12
- **Certification variant:** `structured`
- **Checker:** `families/json-schema-validate-report/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `schema`
- `instance`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `json_schema_validate`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "json_schema_validate", "args": {...}}`).

## Scope

Validate an instance against a Draft 2020-12 JSON Schema and return the sorted unique list of failing RFC 6901 instance JSON Pointers ([] if valid).
