---
name: npi-check-digit
description: "Compute and validate US healthcare NPI check digits (CMS)"
---

# npi-check-digit

- **Standard:** CMS Requirements for National Provider Identifier (NPI) and NPI Check Digit (January 23, 2004 (69 FR 3434)) — https://www.cms.gov/Regulations-and-Guidance/Administrative-Simplification/NationalProvIdentStand/Downloads/NPIcheckdigit.pdf
- **Certification variant:** `structured`
- **Checker:** `families/npi-check-digit/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `npi_text`
- `input_kind`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/check-digits/calc.py`](../../toolkits/check-digits/calc.py) (operation `npi_check`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "npi_check", "args": {...}}`).

## Scope

Compute or validate 10-digit National Provider Identifiers using the CMS Luhn algorithm with the 80840 health-card prefix (constant 24); synthetic random NPIs only.
