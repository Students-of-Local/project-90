---
name: n91-hr-ops-03
description: Route HR sick-leave, PTO, OWBPA, severance, and rehire memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 HR Ops 03 (Sick Leave, OWBPA, Severance & Rehire)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Colorado hours worked + leave usage to HFWA 48h & PHE supplemental bank | `hr-sick-co-hfwa-phe-ledger` | `hrs_worked, used_hrs` |
| Illinois & Chicago timecards to PLAWA 40h & Chicago 40h+40h dual banks | `hr-sick-il-plawa-chicago-dual` | `hrs_worked, is_chicago` |
| Minnesota worker hours (>=80h/yr) to MN ESST 1h/30h & 48h/80h bank | `hr-sick-mn-esst-accrual-cap` | `hrs_worked` |
| Multi-state sick-leave rosters to 90/120-day usage eligibility & rate | `hr-sick-nj-ma-az-or-wait-gate` | `state, days_employed` |
| Unlimited-PTO time-off logs CSV to <10d low-usage & burnout alert list | `hr-pto-unlimited-burnout-audit` | `days_taken` |
| Mid-year hire & term dates + sick policy to frontload vs accrual audit | `hr-sick-frontload-vs-accrual` | `frontload_hrs, accrued_hrs` |
| CA/WA non-exempt sick-leave pay lines + shift/bonus CSV to rate check | `hr-sick-regular-rate-payout` | `base_c, bonus_c, hrs` |
| Mid-year QLE marriage/birth election change to remaining-paycheck spread | `hr-hsa-dcfsa-midyear-qle-prorate` | `delta_c, paychecks_left` |
| Termination agreements + employee DOBs to OWBPA 21/45/7-day window QA | `hr-sep-owbpa-21-45-revocation` | `age, is_group` |
| RIF employee census + retained peers CSV to OWBPA age/title exhibit | `hr-sep-owbpa-decisional-unit` | `ages` |
| Involuntary vs voluntary terminations CSV + states to final-pay SLA | `hr-sep-final-pay-state-timer` | `state, involuntary` |
| Eligible bonus staff + unpaid LOA & separation dates to prorated payout | `hr-sep-prorated-bonus-loa-adj` | `annual_c, active_days` |
| Departing hire sign-on/relocation agreements to pro-rata clawback calc | `hr-sep-signon-reloc-repay-net` | `grant_c, months_left` |
| Lump-sum severance/bonus payout + YTD supplemental wages to 22%/37% tax | `hr-sep-supp-wage-22-37-split` | `payout_c, ytd_supp_c` |
| RIF tenure ledger + severance formula (2wk/yr, min 4wk, max 26wk) to pay | `hr-sep-formula-tier-floor-cap` | `years` |
| CIC / involuntary termination + equity grant terms to accelerated shares | `hr-sep-equity-accel-double-trig` | `unvested, accel_pct` |
| Paycheck on-demand EWA draws CSV vs final payroll check to net tie-out | `hr-sep-earned-wage-access-settle` | `gross_c, ewa_draws` |
| Deceased-employee unpaid final wages to IRS Box 3/5 vs 1099-MISC split | `hr-sep-deceased-employee-wages` | `amount_c, same_year` |
| Annual L&D/WFH stipend advances + mid-year separation to policy rule | `hr-sep-prorated-stipend-claw` | `stipend_c, months_worked` |
| Boomerang rehire dates + prior tenure to ERISA/PTO service-bridging date | `hr-sep-rehire-bridging-service` | `gap_days, prior_months` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
