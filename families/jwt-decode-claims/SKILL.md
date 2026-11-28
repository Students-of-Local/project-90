---
name: jwt-decode-claims
description: "Decode compact JWT header, payload, and exp timestamp (decode-only)"
---

# jwt-decode-claims

- **Standard:** RFC 7519 JSON Web Token (JWT) (May 2015) — https://www.rfc-editor.org/rfc/rfc7519
- **Certification variant:** `structured`
- **Checker:** `families/jwt-decode-claims/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `jwt`
- `verify_signature`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `jwt_decode_claims`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "jwt_decode_claims", "args": {...}}`).

## Scope

Base64url-decode compact JWS tokens (RFC 7519 / RFC 7515 §7.1 / RFC 4648 §5) into header, payload, and RFC 3339 UTC exp_utc (null if absent). Decode only; signature is NOT verified.
