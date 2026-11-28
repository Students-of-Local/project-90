---
name: http-date-imf-fixdate
description: "Format offset timestamps as RFC 9110 IMF-fixdate HTTP headers"
---

# http-date-imf-fixdate

- **Standard:** RFC 9110 HTTP Semantics (June 2022) — https://www.rfc-editor.org/rfc/rfc9110
- **Certification variant:** `structured`
- **Checker:** `families/http-date-imf-fixdate/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `local_timestamp`
- `utc_offset`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/datetime/calc.py`](../../toolkits/datetime/calc.py) (operation `http_date_imf_fixdate`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "http_date_imf_fixdate", "args": {...}}`).

## Scope

Convert local ISO timestamps with explicit UTC offset into strict RFC 9110 §5.6.7 IMF-fixdate strings ("Sun, 06 Nov 1994 08:49:37 GMT").
