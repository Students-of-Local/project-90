---
name: n93-hr-ops-01
description: Route interview calibration, NDA, funnel, HC packet, COI, ISO 100k, FLSA, WTPA, I-9 deadlines/purge, minor permit & CA/NY sick leave memos to 1 of 20 deterministic workflows.
---

# N93 Hr Ops 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Assigned interviewers + calibration ledger CSV to uncalibrated block list | `hr-loop-calibrated-gate-check` |
| Upcoming onsite/technical loop roster + e-sign CSV to unsigned NDA hold | `hr-loop-nda-precheck-gate` |
| ATS stage-transition log CSV to pass-through %, time-to-fill & source ROI | `hr-loop-funnel-conversion-calc` |
| Hiring-committee packet JSON to missing-artifact & calibration gate QA | `hr-loop-hc-packet-completeness` |
| Candidate prior-employer spans + panelist resumes to overlap COI alert | `hr-loop-former-coworker-coi` |
| Campus career-fair booth shifts + staff travel list to 100%-covered grid | `hr-loop-career-fair-booth-sched` |
| ATS debrief outcomes + bar-raiser sign-offs to policy-exception audit | `hr-loop-bar-raiser-veto-log` |
| Interviewer prep packet Markdown to candidate pedigree & age-cue strip | `hr-loop-blind-work-history-prep` |
| ISO option grant + 409A FMV + vesting dates to IRC §422(d) NSO split | `hr-offer-iso-100k-limit-check` |
| Exempt offer salary + work state to federal & CA/NY/WA/CO/AK floor check | `hr-offer-flsa-salary-threshold` |
| Pending extended offers CSV to expiration countdown & follow-up queue | `hr-offer-expiry-countdown` |
| New-hire NY pay profile JSON to NY Labor Law §195.1 WTPA notice fields | `hr-offer-ny-wtpa-notice-gen` |
| Global offer terms + country rules JSON to statutory 13th-mo/FX tie-out | `hr-offer-intl-13th-month-check` |
| Part-time offer scheduled hours/wk to ACA 30h & benefit-tier eligibility | `hr-offer-parttime-benefit-gate` |
| New-hire start dates + Form I-9 timestamps to Sec 1 & Sec 2 3-day audit | `hr-i9-sec1-sec2-deadline-audit` |
| Active I-9 temporary work-auth CSV to 90/60/30-day Supplement B alert | `hr-i9-supp-b-reverify-alert` |
| Employee hire & termination dates CSV to statutory I-9 purge-date ledger | `hr-i9-retention-purge-calc` |
| Teen/seasonal hire roster + state work-permit log to underage gate CSV | `hr-work-permit-minor-docs` |
| CA employee hours/tenure CSV to SB 616 40h/5-day sick leave compliance | `hr-sick-ca-sb616-accrual-cap` |
| NY headcount + hourly worked CSV to 40h/56h Paid Sick Leave ledger | `hr-sick-ny-employer-size-tier` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
