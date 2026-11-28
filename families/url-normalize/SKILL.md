---
name: url-normalize
description: "Syntax-normalize URLs per RFC 3986 §6.2.2 and §5.2.4"
---

# url-normalize

- **Standard:** RFC 3986 Uniform Resource Identifier (URI): Generic Syntax (January 2005) — https://www.rfc-editor.org/rfc/rfc3986
- **Certification variant:** `structured`
- **Checker:** `families/url-normalize/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `url`
- `normalization_level`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `url_normalize`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "url_normalize", "args": {...}}`).

## Scope

Apply strictly RFC 3986 syntax-based normalization (lowercase scheme/host, uppercase percent-encoding hex, decode unreserved percent-encodings, remove dot segments; NO §6.2.3 scheme port/slash rules).
