---
name: budget-variance
description: "Compute planned vs actual budget variance in exact cents and rounded percent with reconciled totals"
---

# budget-variance

- **Standard:** Exact Fixed-Point Cent Accounting & Variance Reconciliation (ISO 4217 USD) — https://www.iso.org/iso-4217-currency-codes.html
- **Promoted from:** `registry/domains/personal-finance.json` row `budget-variance` (`f2f04a7b`)
- **Certification variant:** `structured`
- **Checker:** `families/budget-variance/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `period`
- `currency`
- `categories`

## Deterministic Calculator Toolkit

This family is **100% code-solvable** (`llm_needed: false`) via toolkit [`toolkits/codes-lookup/calc.py`](../../toolkits/codes-lookup/calc.py) (operation `budget_variance`, also dispatched by [`toolkits/script-runner/run.py`](../../toolkits/script-runner/run.py)). In production, run `families/_detector.py` first, then execute the toolkit directly.

## Scope

Compute per-category and total planned vs actual integer-cent variances (`actual_cents - planned_cents`), exact `ROUND_HALF_UP` two-decimal variance percentages, and status (`over`/`under`/`on_budget`).
