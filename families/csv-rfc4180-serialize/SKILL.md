---
name: csv-rfc4180-serialize
description: "Serialize structured JSON records to strict RFC 4180 CSV"
---

# csv-rfc4180-serialize

- **Standard:** RFC 4180 Common Format and MIME Type for CSV Files (October 2005) — https://www.rfc-editor.org/rfc/rfc4180
- **Certification variant:** `structured`
- **Checker:** `families/csv-rfc4180-serialize/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `columns`
- `records`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `csv_rfc4180_serialize`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "csv_rfc4180_serialize", "args": {...}}`).

## Scope

Serialize records containing commas, double quotes, and embedded newlines into strict RFC 4180 §2 CSV (CRLF record terminators, header row, minimal quoting, "" quote escaping).
