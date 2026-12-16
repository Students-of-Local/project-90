# Insurance Actuarial, Claims Payout & Policy Waterfall Suite (15 Standards)

Read the single-key JSON input object, identify its route key, and output ONLY one compact JSON object with `"handler"` and `"input"` copied verbatim. Do NOT compute numbers yourself; `scripts/render.py` computes the deterministic report and `scripts/check.py` verifies it independently.

## Routing Table

| Input top-level key | `handler` |
| --- | --- |
| `ins_ale_claim` | `gov-ins-ale-loss-of-use-receipts` |
| `ins_bf_ibnr` | `gov-ins-bf-ibnr-reserve-blend` |
| `ins_blanket_margin` | `gov-ins-blanket-margin-clause` |
| `ins_debris_tree` | `gov-ins-debris-tree-removal-cap` |
| `ins_excess_tower` | `gov-ins-excess-tower-waterfall` |
| `ins_ilf_relativity` | `gov-ins-ilf-deductible-relativity` |
| `ins_lcm_schedule` | `gov-ins-lcm-schedule-mod-check` |
| `ins_ord_law_abc` | `gov-ins-ordinance-law-abc-split` |
| `ins_other_ins_split` | `gov-ins-other-ins-prorata-split` |
| `ins_rate_indication` | `gov-ins-indicated-rate-change` |
| `ins_rcv_acv` | `gov-ins-rcv-acv-holdback-math` |
| `ins_rental_cap` | `gov-ins-rental-reimburse-cap` |
| `ins_retro_rating` | `gov-ins-retro-rating-minmax-calc` |
| `ins_towing_cap` | `gov-ins-towing-roadside-sublimit` |
| `ins_wind_ded` | `gov-ins-wind-pct-deductible` |

## Rules

1. Output ONLY `{"handler":"<exact-handler>","input":<verbatim-input-object>}` with no prose or markdown fences.
2. Copy `"input"` byte-for-byte with every key, number, boolean, null, and array intact.
3. Never edit, summarize, or drop fields inside `"input"`, even when inputs are malformed or missing fields.

## Examples

Input:
`{"ins_wind_ded":{"building_limit_cents":30000000,"wind_deductible_bp":200,"min_flat_deductible_cents":100000,"gross_wind_loss_cents":2000000}}`

Output:
`{"handler":"gov-ins-wind-pct-deductible","input":{"ins_wind_ded":{"building_limit_cents":30000000,"wind_deductible_bp":200,"min_flat_deductible_cents":100000,"gross_wind_loss_cents":2000000}}}`

Input:
`{"ins_rental_cap":{"covered_repair_days":7,"daily_base_rate_cents":4800,"noncovered_addons_cents":6500,"policy_daily_cap_cents":4000,"policy_max_limit_cents":35000}}`

Output:
`{"handler":"gov-ins-rental-reimburse-cap","input":{"ins_rental_cap":{"covered_repair_days":7,"daily_base_rate_cents":4800,"noncovered_addons_cents":6500,"policy_daily_cap_cents":4000,"policy_max_limit_cents":35000}}}`
