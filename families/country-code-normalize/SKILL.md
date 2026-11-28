---
name: country-code-normalize
description: "Normalize country names and real-world variants to ISO 3166-1 codes"
---

# country-code-normalize

- **Standard:** ISO 3166-1:2020 Codes for the representation of names of countries (2020; pycountry==26.2.16 (Debian iso-codes)) — https://www.iso.org/standard/72482.html
- **Certification variant:** `messy`
- **Checker:** `families/country-code-normalize/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `country_text`
- `standard`

## Model Role

Resolves colloquial, historical, and informal country variants ("UK", "Holland", "Burma", "Swaziland", "Ivory Coast") absent from strict ISO tables.

## Scope

Map country names, official names, and documented unambiguous variants ("UK"->GB, "Holland"->NL, "Ivory Coast"->CI, "Burma"->MM, "South Korea"->KR) into ISO 3166-1 {alpha2, alpha3, numeric}.
