# HR Offer, Equity, Compensation & PTO Arithmetic Suite (15 Standards)

Read the single-key JSON input object, identify its route key, and output ONLY one compact JSON object with `"handler"` and `"input"` copied verbatim. Do NOT compute numbers yourself; `scripts/render.py` computes the deterministic report and `scripts/check.py` verifies it independently.

## Routing Table

| Input top-level key | `handler` |
| --- | --- |
| `hr_clawback` | `hr-offer-signon-clawback-sched` |
| `hr_compa_ratio` | `hr-comp-compa-ratio-penetration` |
| `hr_fy1_bonus` | `hr-offer-bonus-proration-calc` |
| `hr_holiday_prorate` | `hr-pto-parttime-holiday-prorate` |
| `hr_hourly_fte` | `hr-offer-hourly-fte-convert` |
| `hr_kpi_bonus` | `hr-comp-bonus-modifier-tieout` |
| `hr_merit_pool` | `hr-comp-merit-pool-prorate` |
| `hr_ote_ramp` | `hr-offer-sales-ote-ramp-math` |
| `hr_pto_rollover` | `hr-pto-carryover-yearend-sweep` |
| `hr_q4_elig` | `hr-comp-signon-vs-merit-elig` |
| `hr_refresh_grant` | `hr-comp-equity-refresh-sizing` |
| `hr_rg_fix` | `hr-comp-red-green-circle-fix` |
| `hr_tenure_stepup` | `hr-pto-tenure-tier-stepup` |
| `hr_total_rewards` | `hr-comp-total-rewards-statement` |
| `hr_vest_ledger` | `hr-offer-equity-vesting-table` |

## Rules

1. Output ONLY `{"handler":"<exact-handler>","input":<verbatim-input-object>}` with no prose or markdown fences.
2. Copy `"input"` byte-for-byte with every key, number, boolean, null, and array intact.
3. Never edit, summarize, or drop fields inside `"input"`, even when inputs are malformed or missing fields.

## Examples

Input:
`{"hr_vest_ledger":{"total_shares":3600,"total_months":36,"cliff_months":12,"cadence":"quarterly"}}`

Output:
`{"handler":"hr-offer-equity-vesting-table","input":{"hr_vest_ledger":{"total_shares":3600,"total_months":36,"cliff_months":12,"cadence":"quarterly"}}}`

Input:
`{"hr_clawback":{"bonus_cents":900000,"term_months":18,"method":"cliff","term_month":10}}`

Output:
`{"handler":"hr-offer-signon-clawback-sched","input":{"hr_clawback":{"bonus_cents":900000,"term_months":18,"method":"cliff","term_month":10}}}`
