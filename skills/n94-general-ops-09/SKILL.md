---
name: n94-general-ops-09
description: Route HR benefits/QMCSO/COBRA SLA/cap/duration, interview panel, insurance loss-run/quote/subrogation/UW/VIN, and ALWD/Bluebook legal citation memos to 1 of 20 deterministic workflows.
---

# N94 General Ops 09

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| NMSN / QMCSO child medical-support orders to payroll enrollment check | `hr-ben-qmsc-medical-support` |
| Employee base pay + salary-tiered medical premium table to EE cost | `hr-ben-salary-banded-tier-calc` |
| Employer IRC §127 tuition + student-loan repayment to $5,250 annual cap | `hr-ben-student-loan-5250-cap` |
| Health-contingent wellness reward/surcharge JSON to HIPAA/ADA 30% cap | `hr-ben-wellness-ada-30pct-cap` |
| COBRA event type + SSA disability + second-event CSV to max-month end | `hr-cobra-18-29-36-duration-calc` |
| COBRA qualified beneficiaries CSV to 60d election & 45d/30d grace clocks | `hr-cobra-election-grace-timers` |
| Terminated separations flagged COBRA-ineligible to gross-misconduct QA | `hr-cobra-gross-misconduct-flag` |
| Divorce/legal-separation COBRA notices + MA 39-wk plant-closing check | `hr-cobra-ma-subsidy-ma-mini` |
| Active COBRA QB Medicare-enrollment dates to sequencing & cutoff rules | `hr-cobra-medicare-cutoff-audit` |
| COBRA qualifying events CSV to 30-day employer & 14-day admin notice QA | `hr-cobra-notice-44day-sla` |
| COBRA monthly billing rates vs underlying active group rate to 102%/150% | `hr-cobra-premium-102-150-cap` |
| Active 18-month COBRA dependents + divorce/age-26 event to 36-mo extend | `hr-cobra-second-event-notice` |
| Candidate window + interviewer availability to conflict-free loop .ics | `interview-panel-schedule` |
| Carrier 5-year loss-run CSV to annual frequency, severity & loss-ratio table | `loss-run-5yr-summary` |
| Multiple carrier quotes to normalized coverage, exclusion & premium table | `policy-quote-side-by-side` |
| Closed claims + recovery receipts CSV to net-paid & deductible refund tie | `subrogation-recovery-tie` |
| Commercial quote submission packet to missing-item completeness JSON | `underwriting-sub-checklist` |
| Commercial auto vehicle schedule CSV to ISO 3779 VIN check-digit audit | `vin-fleet-schedule-audit` |
| State appellate citations to ALWD Guide dual-parallel local-rule JSON | `leg-alwd-parallel-cite-format` |
| Raw federal & state case citations to Bluebook 21st Ed. JSON & lint | `leg-bluebook-case-cite-norm` |

## Extraction Rules

1. Match the ENTIRE memo title (every word, not just the prefix) after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug. COBRA disambiguation: `18/29/36 max-month` -> `hr-cobra-18-29-36-duration-calc`; `60d election & 45d/30d grace` -> `hr-cobra-election-grace-timers`; `gross-misconduct` -> `hr-cobra-gross-misconduct-flag`; `MA 39-wk plant-closing` -> `hr-cobra-ma-subsidy-ma-mini`; `Medicare-enrollment` -> `hr-cobra-medicare-cutoff-audit`; `30-day employer & 14-day admin` -> `hr-cobra-notice-44day-sla`; `102%/150%` -> `hr-cobra-premium-102-150-cap`; `divorce/age-26 event to 36-mo extend` -> `hr-cobra-second-event-notice`.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
