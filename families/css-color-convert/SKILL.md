---
name: css-color-convert
description: "Convert CSS Color Level 4 notations to 8-bit sRGB hex and RGB"
---

# css-color-convert

- **Standard:** W3C CSS Color Module Level 4 (W3C CRD 23 November 2026) — https://www.w3.org/TR/2026/CRD-css-color-4-20261123/
- **Certification variant:** `structured`
- **Checker:** `families/css-color-convert/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `color_text`
- `target_space`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/format-parse/calc.py`](../../toolkits/format-parse/calc.py) (operation `css_color_convert`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "css_color_convert", "args": {...}}`).

## Scope

Convert CSS Color 4 hex3/hex6, rgb() (comma/space, int/percent), hsl() (comma/space, deg), and 148 CSS4 named colors into lowercase #rrggbb and [r,g,b] using CSS Color 4 §7.1 hslToRgb.
