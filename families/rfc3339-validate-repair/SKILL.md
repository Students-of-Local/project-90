---
name: rfc3339-validate-repair
description: "Repair almost-RFC-3339 log timestamps into strictly valid RFC 3339"
---

# rfc3339-validate-repair

- **Standard:** RFC 3339 Date and Time on the Internet: Timestamps (July 2002) — https://www.rfc-editor.org/rfc/rfc3339
- **Certification variant:** `structured`
- **Checker:** `families/rfc3339-validate-repair/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `raw_timestamp`
- `preserve_offset`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/datetime/calc.py`](../../toolkits/datetime/calc.py) (operation `rfc3339_validate_repair`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "rfc3339_validate_repair", "args": {...}}`).

## Scope

Repair malformed log timestamps (space separators, short -5 offsets, +0530 missing colons, slash dates, unpadded digits, comma fractional seconds, "UTC" suffix) into strictly valid RFC 3339 §5.6 timestamps representing the exact same instant.
