---
name: semver-precedence-sort
description: "Validate and sort release strings by SemVer 2.0.0 §11 precedence"
---

# semver-precedence-sort

- **Standard:** Semantic Versioning 2.0.0 (2.0.0) — https://semver.org/spec/v2.0.0.html
- **Certification variant:** `structured`
- **Checker:** `families/semver-precedence-sort/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `versions`
- `order`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `semver_sort`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "semver_sort", "args": {...}}`).

## Scope

Partition a list of release strings into valid SemVer 2.0.0 strings sorted ascending per §11 precedence (including numeric vs lexical pre-release rules and build-metadata ties) and invalid strings.
