---
name: hts-code-format-lookup
description: "Normalize 10-digit USITC HTS statistical codes and look up official description"
---

# hts-code-format-lookup

- **Standard:** USITC Harmonized Tariff Schedule of the United States (2026HTSRev23 (Revision 23 (2026), effective 2026-11-10)) — https://hts.usitc.gov/
- **Certification variant:** `structured`
- **Checker:** `families/hts-code-format-lookup/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `hts_text`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/codes-lookup/calc.py`](../../toolkits/codes-lookup/calc.py) (operation `hts_format_lookup`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "hts_format_lookup", "args": {...}}`).

## Scope

Normalize loose US Harmonized Tariff Schedule numbers (e.g. '8471.30.0100', '847130 0100') to canonical 10-digit XXXX.XX.XX.XX format and verify existence + exact official USITC article description against 2026 Revision 23. Product-to-HS classification from prose is skipped as non-deterministic.
