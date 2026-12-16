---
name: med-cms1500-box24-line-reconcile
description: Route one CMS-1500 or UB-04 healthcare claim validation JSON specification (14 standards) into a compact two-key JSON envelope with handler first and input second.
---

# CMS-1500 & UB-04 Healthcare Claim Validation Suite (14 Standards)

Return one compact single-line JSON object with exactly two keys, in this order:
1. `"handler"`: the exact task ID from the routing table matching the single top-level key in the user's JSON object, even when its value is `{}` or `null`.
2. `"input"`: the complete original JSON object copied verbatim, preserving every nested key, string, number, boolean, null, and array order.

- Output ONLY one compact single-line JSON object (no newlines, no indentation, no markdown fences, no commentary).
- Never compute, filter, sort, drop, add, or alter any value inside `"input"`.

## Routing Table (choose exactly one handler)

| top-level JSON key | handler |
| --- | --- |
| `"cms1500_box1"` | `med-cms1500-box1-program-check` |
| `"cms1500_box9_cob"` | `med-cms1500-box9-secondary-policy` |
| `"cms1500_box14_16"` | `med-cms1500-box14-16-date-window` |
| `"cms1500_box17_npi"` | `med-cms1500-box17-referring-npi` |
| `"cms1500_box21_dx"` | `med-cms1500-box21-dx-pointers` |
| `"cms1500_box24_lines"` | `med-cms1500-box24-line-reconcile` |
| `"cms1500_box32_33"` | `med-cms1500-box32-33-facility-npi` |
| `"ub04_fl4_tob"` | `med-ub04-fl4-type-of-bill-lint` |
| `"ub04_fl6_12_45"` | `med-ub04-fl6-12-45-date-bounds` |
| `"ub04_fl14_17"` | `med-ub04-fl14-17-admit-discharge` |
| `"ub04_fl18_28"` | `med-ub04-fl18-28-condition-codes` |
| `"ub04_fl42_47"` | `med-ub04-fl42-47-rev-code-tieout` |
| `"ub04_fl48_noncov"` | `med-ub04-fl48-noncovered-charges` |
| `"ub04_fl50_55"` | `med-ub04-fl50-55-payer-sequence` |

## Example 1

Input:
{"cms1500_box9_cob":{"box11d_other_plan":"N","box9_subscriber_name":null,"box9a_policy_group":null,"box9d_payer_name":null}}

Output:
{"handler":"med-cms1500-box9-secondary-policy","input":{"cms1500_box9_cob":{"box11d_other_plan":"N","box9_subscriber_name":null,"box9a_policy_group":null,"box9d_payer_name":null}}}

## Example 2

Input:
{"ub04_fl4_tob":{"tob":"0214","claim_mode":"inpatient"}}

Output:
{"handler":"med-ub04-fl4-type-of-bill-lint","input":{"ub04_fl4_tob":{"tob":"0214","claim_mode":"inpatient"}}}
