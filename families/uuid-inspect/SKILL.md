---
name: uuid-inspect
description: "Inspect RFC 9562 UUID version, variant, and embedded UTC timestamp"
---

# uuid-inspect

- **Standard:** RFC 9562 Universally Unique IDentifiers (UUIDs) (May 2024) — https://www.rfc-editor.org/rfc/rfc9562
- **Certification variant:** `structured`
- **Checker:** `families/uuid-inspect/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `uuid_text`
- `timestamp_format`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `uuid_inspect`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "uuid_inspect", "args": {...}}`).

## Scope

Decode UUID strings from logs into version (1–8 or null), variant (RFC9562/NCS/Microsoft/Future/Nil/Max), and RFC 3339 millisecond UTC timestamp for v1/v6/v7.
