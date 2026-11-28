---
name: cidr-subnet-calc
description: "Calculate IPv4/IPv6 CIDR network, broadcast, host range, and address count"
---

# cidr-subnet-calc

- **Standard:** RFC 4632 Classless Inter-domain Routing (CIDR) (August 2006) — https://www.rfc-editor.org/rfc/rfc4632
- **Certification variant:** `structured`
- **Checker:** `families/cidr-subnet-calc/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `cidr`
- `ip_version`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `cidr_subnet_calc`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "cidr_subnet_calc", "args": {...}}`).

## Scope

Compute network ID, broadcast (null for /31 per RFC 3021, /32, and IPv6 per RFC 4291), first/last host, and total address count from any IPv4 or IPv6 CIDR prefix.
