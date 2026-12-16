---
name: petty-cash-match
description: Route one accounting or AP/AR bookkeeping JSON specification (15 standards) into a compact two-key JSON envelope with handler first and input second.
---

# Accounting & AP/AR Bookkeeping Suite (15 Standards)

Return one compact single-line JSON object with exactly two keys, in this order:
1. `"handler"`: the exact task ID from the routing table matching the single top-level key in the user's JSON object, even when its value is `{}` or `null`.
2. `"input"`: the complete original JSON object copied verbatim, preserving every nested key, string, number, boolean, null, and array order.

- Output ONLY one compact single-line JSON object (no newlines, no indentation, no markdown fences, no commentary).
- Never compute, filter, sort, drop, add, or alter any value inside `"input"`.

## Routing Table (choose exactly one handler)

| top-level JSON key | handler |
| --- | --- |
| `"petty_cash"` | `petty-cash-match` |
| `"retainage_sched"` | `fin-ap-retainage-holdback-sched` |
| `"lien_waiver_gate"` | `fin-ap-lien-waiver-draw-gate` |
| `"po_tolerance"` | `fin-ap-po-tolerance-band-eval` |
| `"four_way_qc"` | `fin-ap-four-way-qc-inspection` |
| `"vendor_stmt_tie"` | `fin-ap-vendor-statement-tieout` |
| `"shortship_debit"` | `fin-ap-shortship-debit-memo` |
| `"stale_check_escheat"` | `fin-ap-stale-check-void-escheat` |
| `"split_po_audit"` | `fin-ap-split-po-structuring` |
| `"grni_accrual"` | `fin-ap-grni-accrual-aging` |
| `"consign_settle"` | `fin-ap-consignment-pull-settle` |
| `"aia_g702"` | `fin-ar-aia-g702-progress-bill` |
| `"milestone_unbilled"` | `fin-ar-milestone-unbilled-sched` |
| `"metered_graduated"` | `fin-ar-metered-graduated-bill` |
| `"midcycle_prorate"` | `fin-ar-midcycle-upgrade-prorate` |

## Example 1

Input:
{"petty_cash":{"opening_float_cents":50000,"physical_cash_cents":35000,"vouchers":[{"voucher_id":"v0","amount_cents":15000}]}}

Output:
{"handler":"petty-cash-match","input":{"petty_cash":{"opening_float_cents":50000,"physical_cash_cents":35000,"vouchers":[{"voucher_id":"v0","amount_cents":15000}]}}}

## Example 2

Input:
{"midcycle_prorate":{"cycle_start":"2026-01-01","cycle_end_exclusive":"2026-01-31","change_date":"2026-01-16","old_plan_cents":3000,"new_plan_cents":6000}}

Output:
{"handler":"fin-ar-midcycle-upgrade-prorate","input":{"midcycle_prorate":{"cycle_start":"2026-01-01","cycle_end_exclusive":"2026-01-31","change_date":"2026-01-16","old_plan_cents":3000,"new_plan_cents":6000}}}
