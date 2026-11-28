---
name: hazmat-hmt-lookup
description: "Resolve 49 CFR 172.101 Hazardous Materials Table entry and §172.202 basic description"
---

# hazmat-hmt-lookup

- **Standard:** 49 CFR 172.101 Hazardous Materials Table & 49 CFR 172.202 (eCFR Title 49 up_to_date_as_of 2026-11-25 (amended 2026-11-12)) — https://www.ecfr.gov/current/title-49/subtitle-B/chapter-I/subchapter-C/part-172/subpart-B/section-172.101
- **Certification variant:** `structured`
- **Checker:** `families/hazmat-hmt-lookup/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `shipping_paper_text`
- `packing_group_basis`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/codes-lookup/calc.py`](../../toolkits/codes-lookup/calc.py) (operation `hazmat_hmt_lookup`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "hazmat_hmt_lookup", "args": {...}}`).

## Scope

Extract UN identification number from shipping-paper prose, disambiguate multi-entry UN numbers via packing_group_basis (or send back if missing), look up exact 49 CFR 172.101 HMT fields, and format the 49 CFR 172.202(a)(1)-(4) basic description in mandatory order.
