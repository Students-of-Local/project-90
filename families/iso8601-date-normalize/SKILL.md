---
name: iso8601-date-normalize
description: "Normalize messy prose dates to ISO 8601 (YYYY-MM-DD)"
---

# iso8601-date-normalize

- **Standard:** ISO 8601-1:2019 (+Amd 1:2022) (2019+Amd1:2022) — https://www.iso.org/standard/70907.html
- **Certification variant:** `messy`
- **Checker:** `families/iso8601-date-normalize/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `date_text`
- `date_order`

## Model Role

Parses CJK dates (2026年3月4日) and ordinal prose ("3rd of March '26") that simple strptime rules miss.

## Scope

Parse conversational, US/EU numeric, CJK, and ordinal dates with explicit date_order into strict ISO 8601 calendar dates YYYY-MM-DD.
