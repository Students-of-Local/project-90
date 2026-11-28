---
name: spdx-expression-normalize
description: "Normalize prose license statements to canonical SPDX expressions"
---

# spdx-expression-normalize

- **Standard:** SPDX License Expressions (SPDX v3.0.1 Annex; License List v3.29.0 (2026-09-16)) — https://spdx.github.io/spdx-spec/v3.0.1/annexes/spdx-license-expressions/
- **Certification variant:** `messy`
- **Checker:** `families/spdx-expression-normalize/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `license_text`
- `spdx_version`

## Model Role

Maps informal license names ("Apache 2", "3-clause BSD", "GPLv2 or later") and dual/compound prose into valid SPDX algebra.

## Scope

Convert messy human license prose (informal names, dual-licensing, AND/OR combinations) into valid SPDX License Expressions checked for algebraic equivalence against pinned SPDX License List v3.29.0.
