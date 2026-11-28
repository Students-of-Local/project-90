---
name: email-addr-extract
description: "Extract and deobfuscate RFC 5322 email addresses from messy prose"
---

# email-addr-extract

- **Standard:** RFC 5322 Internet Message Format (October 2008) — https://www.rfc-editor.org/rfc/rfc5322
- **Certification variant:** `messy`
- **Checker:** `families/email-addr-extract/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `text`
- `deobfuscate`

## Model Role

Deobfuscates natural-language email masks ("jane at example dot org", "(at)", spaced "@") while rejecting oversized/invalid strings.

## Scope

Extract all valid RFC 5322 §3.4.1 dot-atom email addresses (enforcing RFC 5321 §4.5.3.1 length limits) in order of appearance from prose containing obfuscated addresses ("at"/"dot", "(at)", spaced "@") and invalid noise.
