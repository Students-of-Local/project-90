---
name: config-migrate
description: "Losslessly convert configuration documents across JSON, YAML, and TOML with round-trip semantic equality"
---

# config-migrate

- **Standard:** RFC 8259 (JSON), YAML 1.2, TOML v1.0.0 — https://toml.io/en/v1.0.0
- **Promoted from:** `registry/tasks.json` row `config-migrate` (`f2f04a7b`)
- **Certification variant:** `structured`
- **Checker:** `families/config-migrate/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `source_format`
- `target_format`
- `content`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `config_migrate`, also dispatched by [`toolkits/script-runner/run.py`](../../toolkits/script-runner/run.py)). In production, run `families/_detector.py` first, then execute the toolkit directly.

## Scope

Parse a configuration document in `source_format` (`json`, `yaml`, or `toml`) and emit semantically equivalent configuration in `target_format` preserving booleans, integers, strings, and nested tables.
