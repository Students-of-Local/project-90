---
name: prop-ins-edu-gov-suite-a
description: Route unstructured property, insurance, education and government memos to 20 deterministic workflows and extract exact typed fields into JSON.
---

# Property, Insurance, Education & Gov Ops Suite A

Read the memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited deterministic script computes and verifies it from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Vacated unit make-ready vendor bills CSV vs turn budget to variance & days-down | `gov-re-unit-turn-budget-variance` |
| County parcel assessments CSV vs subject property to $/sqft tax-appeal equity grid | `gov-re-tax-appeal-equity-grid` |
| Property work-order tickets CSV + priority SLA matrix to breach & dispatch audit | `gov-re-workorder-sla-countdown` |
| Maintenance vendor compliance CSV (COI expiry, W-9, license) to PO dispatch gate | `gov-re-vendor-coi-w9-dispatch` |
| Vacant unit & seasonal freeze-alert inspection CSV to winterization compliance log | `gov-re-vacant-winterization-log` |
| 52-week wage statement CSV + state WC min/max table to AWW & weekly TTD benefit | `gov-ins-wc-ttd-aww-weekly-cap` |
| Contractor repair scope CSV (RCV, tax, O&P 10/10, deprec) to claim settlement tie | `gov-ins-xact-scope-op-tieout` |
| Producer CE course completions CSV + state cycle rules to ethics/flood/LTC gap | `gov-ins-producer-ce-deficit-chk` |
| Agency commission receipts CSV + new/renewal split rules to producer pay sheet | `gov-ins-producer-new-renew-tier` |
| Multi-state employer WC policies CSV to state notice-poster & EMR packet audit | `gov-ins-wc-posting-mod-delivery` |
| Student item-response matrix CSV to CTT p-value difficulty & point-biserial | `gov-edu-ctt-item-discrimination` |
| Canvas/LMS gradebook CSV + drop-lowest-N & category weights to final course % | `gov-edu-weighted-drop-lowest-calc` |
| Raw exam scores CSV + target mean/SD or sqrt-curve formula to curved grades | `gov-edu-exam-curve-zscore-clamp` |
| Dual-grader essay/project scores CSV to >threshold adjudication & Cohen kappa | `gov-edu-interrater-calibration` |
| Course learning-outcomes table + exam items CSV to Bloom-level coverage map | `gov-edu-bloom-objective-align` |
| Excused-absence / waived quiz flags CSV to proportional weight redistribution | `gov-edu-excused-weight-rebalance` |
| PhD/MS student cohort milestones CSV to candidacy & 7-year time-to-degree audit | `gov-edu-grad-time-to-degree-clock` |
| Applicant packet checklist + reader scores CSV to completeness & score tie-out | `gov-edu-admissions-file-rubric` |
| Student Pomodoro/focus log CSV + weekly exam goals to subject-hour balance | `gov-edu-study-pomodoro-hour-tie` |
| Practice-test missed questions CSV (MCAT/LSAT/Bar/STEM) to topic weakness & .ics | `gov-edu-error-log-retest-sched` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to one exact row and copy that `workflow` slug.
2. Ignore lead-in text. Extract only explicit `- key: value` bullets into `fields`.
3. Never invent keys. If a bullet is absent from the input, OMIT that key completely (do NOT add it as `""`, `null`, or `[]`). Copy every bullet key character-for-character.
4. Keep values typed as written: integers -> JSON numbers; `true`/`false` -> booleans; quoted strings stay strings. A quoted string containing `|`, `,`, `;`, or `:` (like `"grp:100:1:10,20|oth:200:0:30"`) MUST stay ONE single JSON string verbatim (NEVER split into an array or object!).
5. If a memo has `(no details provided)` or no bullets, return `{"workflow":"<slug>","fields":{}}`.
6. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Examples (synthetic)

```
Subject: Sample Weighted Ledger
- ref_id: "X-9"
- groups: "grp:100:1:10,20,30|oth:200:0:40,50"
=> {"workflow":"<exact-slug>","fields":{"ref_id":"X-9","groups":"grp:100:1:10,20,30|oth:200:0:40,50"}}

Subject: Sample Partial Intake
- id_tag: "T-1"
=> {"workflow":"<exact-slug>","fields":{"id_tag":"T-1"}}
```
