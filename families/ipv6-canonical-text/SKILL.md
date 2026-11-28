---
name: ipv6-canonical-text
description: "Canonicalize IPv6 text addresses per RFC 5952 §4"
---

# ipv6-canonical-text

- **Standard:** RFC 5952 A Recommendation for IPv6 Address Text Representation (August 2010) — https://www.rfc-editor.org/rfc/rfc5952
- **Certification variant:** `structured`
- **Checker:** `families/ipv6-canonical-text/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `ipv6_text`
- `format_profile`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `ipv6_canonical`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "ipv6_canonical", "args": {...}}`).

## Scope

Convert IPv6 addresses in any text form into strict RFC 5952 canonical text (suppress leading zeros, shorten longest run >=2 zeros with leftmost tie-break, lowercase hex, ::ffff:a.b.c.d) or report valid:false.
