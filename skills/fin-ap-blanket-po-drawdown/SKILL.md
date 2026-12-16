---
name: fin-ap-blanket-po-drawdown
description: Route one accounting, AP/AR rollforward, accrual, or compliance JSON specification (15 standards) into a compact two-key JSON envelope with handler first and input second.
---

# Accounting, Accrual & AP/AR Rollforward Suite (15 Standards)

Return one compact single-line JSON object with exactly two keys, in this order:
1. `"handler"`: the exact task ID from the routing table matching the single top-level key in the user's JSON object, even when its value is `{}` or `null`.
2. `"input"`: the complete original JSON object copied verbatim, preserving every nested key, string, number, boolean, null, and array order.

- Output ONLY one compact single-line JSON object (no newlines, no indentation, no markdown fences, no commentary).
- Never compute, filter, sort, drop, add, or alter any value inside `"input"`.

## Routing Table (choose exactly one handler)

| top-level JSON key | handler |
| --- | --- |
| `"blanket_po"` | `fin-ap-blanket-po-drawdown` |
| `"vendor_deposit"` | `fin-ap-vendor-deposit-apply` |
| `"backup_withhold"` | `fin-ap-24pct-backup-withholding` |
| `"pcard_audit"` | `fin-ap-pcard-receipt-mcc-audit` |
| `"gsa_per_diem"` | `fin-ap-gsa-per-diem-cap-split` |
| `"utility_accrual"` | `fin-ap-utility-meter-accrual` |
| `"customs_7501"` | `fin-ap-customs-7501-broker-tie` |
| `"retail_chargeback"` | `fin-ap-retailer-chargeback-log` |
| `"parent_ar_rollup"` | `fin-ar-parent-child-stmt-rollup` |
| `"card_dispute"` | `fin-ar-chargeback-dispute-tie` |
| `"comm_clawback"` | `fin-ar-commission-clawback-calc` |
| `"unbilled_ar"` | `fin-ar-unbilled-ar-rollforward` |
| `"cust_deposit"` | `fin-ar-customer-deposit-roll` |
| `"gift_breakage"` | `fin-ar-gift-card-breakage-calc` |
| `"nsf_reinstate"` | `fin-ar-nsf-check-reinstatement` |

## Example 1

Input:
{"backup_withhold":{"invoices":[{"invoice_id":"i0","gross_cents":10000}]}}

Output:
{"handler":"fin-ap-24pct-backup-withholding","input":{"backup_withhold":{"invoices":[{"invoice_id":"i0","gross_cents":10000}]}}}

## Example 2

Input:
{"unbilled_ar":{"contracts":[{"contract_id":"c0","opening_cents":1000,"earned_cents":2000,"billed_cents":1500}]}}

Output:
{"handler":"fin-ar-unbilled-ar-rollforward","input":{"unbilled_ar":{"contracts":[{"contract_id":"c0","opening_cents":1000,"earned_cents":2000,"billed_cents":1500}]}}}
