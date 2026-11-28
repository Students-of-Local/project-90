---
name: json-merge-patch
description: "Generate valid RFC 7396 JSON Merge Patch transforming before -> after"
---

# json-merge-patch

- **Standard:** RFC 7396 JSON Merge Patch (October 2014) — https://www.rfc-editor.org/rfc/rfc7396
- **Certification variant:** `structured`
- **Checker:** `families/json-merge-patch/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `before`
- `after`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `json_merge_patch`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "json_merge_patch", "args": {...}}`).

## Scope

Compute any valid RFC 7396 JSON Merge Patch (null deletes keys; arrays replace atomically) transforming before into after (no explicit null values in after).
