---
name: n91-hr-ops-07
description: Route workforce-management, global notice, staffing, and HR ops memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 HR Ops 07 (WFM, Global Notice & Staffing Ops)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Full-time union roster weekly hours CSV to 40-hour CBA guarantee makeup | `hr-wfm-union-40h-guarantee-check` | `worked_hrs` |
| Alternative 4x10 / 9x80 workweek schedules to CA Labor Code §511 QA | `hr-wfm-compressed-4x10-election` | `yes_votes, total_votes` |
| 9/80 compressed schedule punches to noon-Friday FLSA workweek split QA | `hr-wfm-9-80-flsa-workweek-split` | `wk1_hrs, wk2_hrs` |
| Staffing agency temp hours CSV + contract conversion tiers to fee calc | `hr-wfm-temp-to-perm-hours-track` | `hours_worked, tier_hours` |
| Holiday shift preferences + prior-year worked history to fair schedule | `hr-wfm-holiday-sign-up-lottery` | `staff_ids, prior_worked` |
| CA 5-6h & 10-12h shift meal waivers CSV to signed-validity & revoke QA | `hr-wfm-labor-law-meal-waiver-qa` | `shift_hrs, signed` |
| Terminated H-1B/L-1/TN/O-1/E-3 employees CSV to 60-day grace & I-94 end | `hr-immig-60day-grace-period-calc` | `i94_days_left` |
| EMEA separation roster + hire dates to UK/DE/FR statutory notice days | `hr-global-uk-de-fr-notice-calc` | `country, years` |
| UK variable-hour/overtime payroll 52-wk history to holiday-pay average | `hr-global-uk-holiday-pay-52wk` | `wk_pays_c` |
| Australia/UK/Canada Working Holiday visa hires CSV to 6-month host cap | `hr-global-working-holiday-cap` | `months_worked` |
| UK employee share-code / eVisa status CSV to Home Office RTW recheck | `hr-global-uk-right-to-work-ecs` | `days_to_expiry` |
| Municipal emergency-response overtime + fringe CSV to FEMA Category B | `hr-soc-disaster-fema-force-labor` | `ot_c, fringe_c` |
| University semester course assignments CSV to adjunct CBA tier & cap | `hr-soc-higher-ed-adjunct-union` | `credits, cap_credits` |
| Staffing-agency VMS invoice CSV vs approved manager timecards to tie-out | `hr-biz-vms-staffing-invoice-tie` | `inv_hrs, approved_hrs` |
| Employee moving receipts CSV to post-TCJA taxable vs non-taxable W-2 | `hr-biz-relocation-accountable` | `receipt_c, is_military` |
| Employee referral ledger + HRIS hire/term CSV to 90-day payout batch | `hr-biz-referral-bonus-90d-cliff` | `days_active, still_active` |
| Terminated HRIS list vs Okta/SaaS seat billing CSV to orphan license | `hr-biz-saas-license-offboard-recl` | `termed, active_seats` |
| Active employees + contractors CSV to SOC 2 CC1.4/CC6.2 evidence tie | `hr-biz-soc2-personnel-evidence` | `staff_ids, bg_checked` |
| Employee Resource Group budgets + event expense CSV to cap & ROI table | `hr-biz-erg-budget-spend-rollup` | `budget_c, spends` |
| Tuition reimbursement claims + transcripts to grade >=B & $5,250 QA | `hr-biz-tuition-127-grade-audit` | `claim_c, grade` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
