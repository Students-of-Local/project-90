---
name: nutrition-label-rounding
description: "Apply FDA 21 CFR 101.9(c) nutrition-label rounding rules and %DV calculation"
---

# nutrition-label-rounding

- **Standard:** 21 CFR 101.9 Nutrition Labeling of Food (eCFR Title 21 §101.9 up_to_date_as_of 2026-11-25) — https://www.ecfr.gov/current/title-21/chapter-I/subchapter-B/part-101/subpart-A/section-101.9
- **Certification variant:** `structured`
- **Checker:** `families/nutrition-label-rounding/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `nutrients_per_serving`
- `population`
- `dv_basis`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/codes-lookup/calc.py`](../../toolkits/codes-lookup/calc.py) (operation `nutrition_label_round`). In production, run `families/_detector.py` first, then execute the toolkit directly (or route messy text to `{"op": "nutrition_label_round", "args": {...}}`).

## Scope

Convert unrounded per-serving lab/recipe nutrient amounts into FDA Nutrition Facts declared values (11 core nutrients) using exact 21 CFR 101.9(c) increments and '0'/'<1'/'<5' thresholds, plus whole-percent %DV per §101.9(c)(9) and (d)(7)(ii) (unrounded actual basis, adults & children >=4 yr).
