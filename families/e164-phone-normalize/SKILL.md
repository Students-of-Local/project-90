---
name: e164-phone-normalize
description: "Normalize national and loose phone strings to ITU-T E.164"
---

# e164-phone-normalize

- **Standard:** ITU-T Recommendation E.164 (02/2026) — https://www.itu.int/rec/T-REC-E.164
- **Certification variant:** `messy`
- **Checker:** `families/e164-phone-normalize/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `number`
- `country`

## Model Role

Strips surrounding signature noise (e.g. "(ask for desk 4)") and handles messy punctuation before E.164 formatting.

## Scope

Normalize messy signature-block and CRM phone strings (dots, spaces, 00-prefixes, extension notes) with country context into strict ITU-T E.164 (+CCNNN...), validated by pinned phonenumbers==9.0.44.
