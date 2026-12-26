---
name: n93-hr-ops-03
description: Route COBRA, ADA, VETS-4212, PIP, and org-structure memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 HR Ops 03 (COBRA, ADA, VETS, PIP & Org Span)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| COBRA active QB roster + plan OE changes to same-as-active OE rights | `hr-cobra-open-enrollment-rights` |
| COBRA participant ACH payment & NSF bounce log to insignificant shortfall | `hr-cobra-ach-autopay-nsf-grace` |
| ADA accommodation requests CSV to interactive-process SLA & review | `hr-ada-interactive-process-log` |
| Workers'-comp restricted-duty timecards + TPD rate to wage-diff pay | `hr-workers-comp-light-duty-pay` |
| HRIS document folder metadata CSV to ADA medical-file segregation QA | `hr-ada-medical-privacy-segreg` |
| Federal contractor workforce & hire CSV to VETS-4212 annual counts | `hr-vets-4212-contractor-rollup` |
| CA payroll W-2 Box 5 & hours CSV to SB 973/SB 1162 pay-band quartiles | `hr-ca-paydata-sb973-quartiles` |
| Illinois >=100-EE payroll & demographic CSV to IDOL EPRC filing check | `hr-il-eprc-pay-cert-audit` |
| Employee state/supervisor roster + LMS logs to CA/NY/IL/CT training QA | `hr-safety-harassment-train-cad` |
| Insurer WC loss-run claims CSV vs OSHA 300 log to unreported-claim audit | `hr-workers-comp-loss-run-tie` |
| Active PIP milestones CSV to overdue check-in & outcome-decision queue | `hr-perf-pip-30-60-90-tracker` |
| Proposed promotion nominations CSV to tenure, rating & band-jump QA | `hr-perf-promotion-gate-audit` |
| Survey benchmark P50 CSV + aging % + geo-tier table to refreshed bands | `hr-comp-market-band-aging-geo` |
| Newly promoted/hired managers CSV to 90-day leadership training & survey | `hr-perf-new-mgr-90d-upward-check` |
| M&A / critical-talent retention bonus agreements to milestone payout schedule | `hr-comp-retention-bonus-tranche` |
| HRIS hierarchy CSV to manager span-of-control <3 and >12 outlier table | `hr-org-span-outlier-audit` |
| Primary + dotted-line matrix reporting CSV to multi-edge cycle check | `hr-org-matrix-dotted-cycle` |
| Active employees + LOA/terminated managers CSV to orphaned-report alert | `hr-org-inactive-mgr-orphans` |
| Key leadership roles + succession candidates CSV to bench-depth report | `hr-org-succession-bench-matrix` |
| Hire & termination cohort CSV to 30/60/90-day early turnover scorecard | `hr-analytics-90d-early-attrition` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
