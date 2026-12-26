---
name: hr-people-ops-admin-suite-a
description: Route HR/people-ops memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# HR People Ops Admin Suite A

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Raw ATS application source & referrer notes to canonical channel CSV | `hr-resume-referral-source-norm` |
| Behavioral/medical applicant NPI + exclusion CSV to OIG/SAM match gate | `hr-screen-clinical-npi-oig-gate` |
| Grant-funded offer salary + fund codes CSV to funding-split & term notice | `hr-offer-nonprofit-grant-split` |
| Monthly active staff CSV + OIG/SAM/State Medicaid lists to sanction scan | `hr-healthcare-sanction-screen` |
| Childcare/school staff clearance CSV to FBI/state-abuse renewal queue | `hr-childcare-fingerprint-log` |
| Hired/rehired employees CSV + state directory feed to 20-day filing SLA | `hr-new-hire-state-report-lag` |
| Washington hourly punch CSV to 2nd-to-5th hr meal & 10-min rest audit | `hr-timecard-wa-meal-rest-rules` |
| Seattle retail/food shift edits CSV to 14-day predictability & clopening | `hr-timecard-seattle-secure-sched` |
| LMS completion timestamps vs clock-in CSV to off-the-clock LMS audit | `hr-timecard-training-meeting-pay` |
| Employee PTO-donation transfers CSV to IRS medical-emergency dollar bank | `hr-pto-leave-donation-pool` |
| Dec 31 employee PTO balances + policy caps CSV to Jan 1 rollover CSV | `hr-pto-carryover-yearend-sweep` |
| School-year contract teachers + sick/personal bank CSV to summer carryover | `hr-pto-school-teacher-personal` |
| California Earnings Withholding Order CSV to CA SB 1477/AB 2380 limits | `hr-garnish-ca-ewg-calc` |
| Union craft hours worked CSV + CBA H&W trust rates to monthly remit | `hr-ben-union-hw-trust-remit` |
| Adjunct faculty credit-hours CSV to IRS 2.25-hr/credit ACA FT safe harbor | `hr-aca-edu-adjunct-225hr-rule` |
| Job-group incumbency CSV vs external Census availability to AAP goals | `hr-ofccp-aap-utilization-goals` |
| Employee salaries + level/geo pay-band CSV to compa-ratio & penetration | `hr-comp-compa-ratio-penetration` |
| Out-of-band employee comp CSV to green-circle raise & red-circle lump-sum | `hr-comp-red-green-circle-fix` |
| Base, bonus, RSU vest, 401k match & ER health cost CSV to Total Rewards | `hr-comp-total-rewards-statement` |
| Q4 late-year hires CSV to merit-cycle & annual-bonus eligibility cutoff | `hr-comp-signon-vs-merit-elig` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. If there are zero `- ` lines in the input, leave `fields` empty; if even ONE `- ` line appears in the input, extract that line into `fields` (never leave `fields` empty!).
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
