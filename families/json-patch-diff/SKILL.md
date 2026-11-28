---
name: json-patch-diff
description: "Generate valid RFC 6902 JSON Patch transforming before -> after"
---

# json-patch-diff

- **Standard:** RFC 6902 JavaScript Object Notation (JSON) Patch (April 2013) — https://www.rfc-editor.org/rfc/rfc6902
- **Certification variant:** `structured`
- **Checker:** `families/json-patch-diff/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `before`
- `after`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `json_patch_diff`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "json_patch_diff", "args": {...}}`).

## Scope

Compute any valid RFC 6902 JSON Patch array (using RFC 6901 JSON Pointer escaping including ~0/~1) that transforms before into after.
