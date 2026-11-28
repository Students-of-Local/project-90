---
name: mac-eui48-normalize
description: "Normalize EUI-48 MAC addresses and decode multicast / LAA bits"
---

# mac-eui48-normalize

- **Standard:** IEEE Std 802 / IEEE RA Guidelines for Use of EUI, OUI, and CID (IEEE Std 802) — https://standards.ieee.org/wp-content/uploads/import/documents/tutorials/eui.pdf
- **Certification variant:** `structured`
- **Checker:** `families/mac-eui48-normalize/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `mac_text`
- `canonical_style`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `mac_eui48_normalize`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "mac_eui48_normalize", "args": {...}}`).

## Scope

Normalize Cisco, Windows, Linux, and bare hex MAC addresses to lowercase colon-separated aa:bb:cc:dd:ee:ff and report IEEE 802 I/G (multicast) and U/L (locally administered) bits.
