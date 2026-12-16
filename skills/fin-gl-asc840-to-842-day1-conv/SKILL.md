# Technical GAAP/IFRS GL Accounting, Consolidation, Pension & PPA Suite (15 Standards)

Read the single-key JSON input object, identify its route key, and output ONLY one compact JSON object with `"handler"` and `"input"` copied verbatim. Do NOT compute numbers yourself; `scripts/render.py` computes the deterministic report and `scripts/check.py` verifies it independently.

## Routing Table

| Input top-level key | `handler` |
| --- | --- |
| `gl_asc842_day1` | `fin-gl-asc840-to-842-day1-conv` |
| `gl_ias41_bio` | `fin-gl-bio-asset-ias41-fvlcts` |
| `gl_branch_hq` | `fin-gl-branch-hq-current-tieout` |
| `gl_carbon_cap` | `fin-gl-carbon-credit-cap-trade` |
| `gl_asu2018_15` | `fin-gl-cloud-impl-asu2018-15` |
| `gl_comm_mtm` | `fin-gl-commodity-broker-mtm-inv` |
| `gl_debt_oid` | `fin-gl-debt-issuance-oid-amort` |
| `gl_dim_tags` | `fin-gl-dimension-tag-complete` |
| `gl_asc410_30_env` | `fin-gl-env-remediation-410-30` |
| `gl_asc323_eq` | `fin-gl-equity-method-asc323` |
| `gl_asc450_legal` | `fin-gl-legal-loss-asc450-range` |
| `gl_asc805_earnout` | `fin-gl-ma-earnout-asc805-fv` |
| `gl_nci_roll` | `fin-gl-nci-consolidation-roll` |
| `gl_asc715_pension` | `fin-gl-pension-asc715-npbc-oci` |
| `gl_asc805_ppa` | `fin-gl-ppa-goodwill-opening-bs` |

## Rules

1. Output ONLY `{"handler":"<exact-handler>","input":<verbatim-input-object>}` with no prose or markdown fences.
2. Copy `"input"` byte-for-byte with every key, number, boolean, null, and array intact.
3. Never edit, summarize, or drop fields inside `"input"`, even when inputs are malformed or missing fields.

## Examples

Input:
`{"gl_asc842_day1":{"lease_liability_cents":750000,"prepaid_rent_cents":10000,"initial_direct_costs_cents":5000,"deferred_rent_liability_cents":25000,"unamortized_tia_cents":10000,"accrued_rent_cents":0}}`

Output:
`{"handler":"fin-gl-asc840-to-842-day1-conv","input":{"gl_asc842_day1":{"lease_liability_cents":750000,"prepaid_rent_cents":10000,"initial_direct_costs_cents":5000,"deferred_rent_liability_cents":25000,"unamortized_tia_cents":10000,"accrued_rent_cents":0}}}`

Input:
`{"gl_nci_roll":{"nci_ownership_bp":2000,"beginning_nci_cents":400000,"sub_net_income_cents":150000,"sub_dividends_cents":30000,"fv_stepup_amort_cents":10000}}`

Output:
`{"handler":"fin-gl-nci-consolidation-roll","input":{"gl_nci_roll":{"nci_ownership_bp":2000,"beginning_nci_cents":400000,"sub_net_income_cents":150000,"sub_dividends_cents":30000,"fv_stepup_amort_cents":10000}}}`
