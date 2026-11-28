---
name: currency-minor-units
description: "Convert formatted currency amounts into exact ISO 4217 integer minor units"
---

# currency-minor-units

- **Standard:** ISO 4217:2015 Codes for the representation of currencies (2015; SIX List One Pblshd=2026-09-17) — https://www.iso.org/standard/64758.html
- **Certification variant:** `messy`
- **Checker:** `families/currency-minor-units/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `amount_text`
- `currency_hint`

## Model Role

Disambiguates locale-specific thousand/decimal separators (e.g. European €1.234,56 vs US $1,234.56) across 0/2/3-decimal currencies.

## Scope

Parse formatted monetary amounts across 0-decimal (JPY/KRW), 2-decimal (USD/EUR including European 1.234,56), and 3-decimal (KWD/BHD/OMR) currencies into exact integer minor units per ISO 4217 / SIX List One.
