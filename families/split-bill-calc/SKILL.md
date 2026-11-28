---
name: split-bill-calc
description: "Extract natural-language receipt assignments and compute an exact-cent proportional group bill split"
---

# split-bill-calc

- **Standard:** Exact Fixed-Point Cent Allocation & Largest-Remainder Rounding — https://www.iso.org/iso-4217-currency-codes.html
- **Promoted from:** `registry/domains/personal-finance.json` row `split-bill-calc` (`f2f04a7b`)
- **Certification variant:** `messy`
- **Checker:** `families/split-bill-calc/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `participants`
- `receipt_note`
- `tax_cents`
- `tip_cents`

## Scope

Requires a model (`llm_needed: true`) to parse free-text meal/trip receipt notes ("shared equally", "split between A and B", "Alice had X") into per-person subtotals, allocate proportional tax and tip using largest-remainder integer-cent rounding (alphabetical tie-break), and emit reconciled JSON matching `grand_total_cents`.
