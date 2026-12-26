---
name: n92-hr-ops-05
description: Route HR analytics, Bradford absence, eNPS anonymity, WFM scheduling & fatigue-rotation memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Hr Ops 05

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Separations + performance ratings CSV to regrettable vs non-regret rate | `hr-analytics-regret-turnover` |
| Unplanned sick/absence spell CSV to Bradford Factor (S^2 * D) scoring | `hr-analytics-bradford-absence` |
| Employee engagement survey scores CSV to eNPS & k>=5 slice suppression | `hr-analytics-enps-k5-anonymity` |
| Retroactive HRIS manager/cost-center edits to timesheet & approval diff | `hr-org-transfer-retro-cascade` |
| Job-level history log CSV to median time-in-level & promotion rate | `hr-org-promo-velocity-cohort` |
| HRIS business titles vs canonical job-catalog codes to title-drift QA | `hr-org-job-arch-title-drift` |
| Closed requisitions CSV (internal transfer vs external hire) to fill % | `hr-analytics-internal-fill-ratio` |
| Rolling 8-week non-exempt hours CSV to chronic-OT & burnout risk flag | `hr-analytics-overtime-burn-alert` |
| Aggregated anonymized ATS stage counts by EEO group to funnel parity | `hr-analytics-dei-pipeline-yield` |
| Master employee HRIS export CSV to missing manager/dob/state/email QA | `hr-analytics-hris-data-hygiene` |
| Hospital/plant weekly shift grid + worker license CSV to expired gate | `hr-wfm-credential-gated-shifts` |
| Union worker seniority ranks + shift/vacation bids CSV to award table | `hr-wfm-union-seniority-bid-alloc` |
| Production line / unit shifts + break windows to floater coverage plan | `hr-wfm-break-relief-floater-sim` |
| Store hourly POS sales + scheduled vs actual labor CSV to SPLH audit | `hr-wfm-splh-labor-variance` |
| Retail/hospitality published schedule CSV to <11h clopening conflict QA | `hr-wfm-clopening-11h-gap-lint` |
| Transit/school-bus split-shift routes CSV to unpaid-gap & bidding check | `hr-wfm-split-shift-commute-min` |
| Morning sick call-outs + standby pool CSV to zero-OT replacement match | `hr-wfm-standby-pool-call-fill` |
| 24/7 plant night/day rotating shifts to forward-rotation fatigue QA | `hr-wfm-fatigue-night-rotation` |
| Armed/unarmed security post schedule to BSIS guard card & firearm QA | `hr-wfm-security-guard-card-post` |
| Scheduled shifts vs punch logs CSV to NCNS / tardy / early-out classify | `hr-wfm-attendance-no-call-noshow` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
