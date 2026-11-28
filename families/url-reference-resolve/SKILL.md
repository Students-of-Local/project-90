---
name: url-reference-resolve
description: "Resolve relative URI references against a base URI (RFC 3986 §5.2)"
---

# url-reference-resolve

- **Standard:** RFC 3986 Uniform Resource Identifier (URI): Generic Syntax (January 2005) — https://www.rfc-editor.org/rfc/rfc3986
- **Certification variant:** `structured`
- **Checker:** `families/url-reference-resolve/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `base_uri`
- `reference`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `url_reference_resolve`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "url_reference_resolve", "args": {...}}`).

## Scope

Resolve relative references (dot segments, root paths, network paths, query/fragment overrides) against a base URI per RFC 3986 §5.2, verified against all 41 RFC 3986 §5.4 normal and abnormal examples.
