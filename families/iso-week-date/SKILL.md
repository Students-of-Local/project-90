---
name: iso-week-date
description: "Convert calendar dates to ISO 8601 week dates (YYYY-Www-D)"
---

# iso-week-date

- **Standard:** ISO 8601-1:2019 (2019) — https://www.iso.org/standard/70907.html
- **Certification variant:** `structured`
- **Checker:** `families/iso-week-date/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `calendar_date`
- `date_order`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/datetime/calc.py`](../../toolkits/datetime/calc.py) (operation `iso_week_date`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "iso_week_date", "args": {...}}`).

## Scope

Convert calendar dates (heavily sampled around Dec 28–Jan 4 year boundaries and W53 leap weeks) into ISO 8601 week dates YYYY-Www-D.
