---
name: hr-analytics-sick-day-cluster
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Employee Mon/Fri & pre-holiday absence logs to pattern outlier stats | `hr-analytics-sick-day-cluster` |
| Manager & direct-report IANA timezones to >5hr timezone-gap span audit | `hr-analytics-span-by-geo-timezone` |
| 401(k) hardship distribution log + payroll deferral feed to rules QA | `hr-ben-401k-hardship-suspend-qa` |
| Company KPI score + individual rating + target bonus to final bonus pool | `hr-comp-bonus-modifier-tieout` |
| Unvested RSU overhang + performance rating + level target to refresh | `hr-comp-equity-refresh-sizing` |
| Merit review ratings + hire dates + dept budget % to salary matrix tie | `hr-comp-merit-pool-prorate` |
| Payroll disposable earnings + creditor writ to CCPA 25% / 30x floor math | `hr-garnish-ccpa-creditor-cap` |
| Child-support IWO orders + disposable pay to 50/55/60/65% CCPA ceiling | `hr-garnish-child-support-iwo` |
| IRS Form 668-W tax levy + filing status/exemptions to Pub 1494 deduction | `hr-garnish-irs-levy-pub1494` |
| Multiple active writs (tax levy, IWO, Ch13, creditor) to priority split | `hr-garnish-priority-waterfall` |
| Multi-timezone panelist calendars + candidate hours to valid loop slots | `hr-loop-tz-window-intersect` |
| Live coding/work-sample session logs to duration, pause & ADA audit | `hr-loop-work-sample-timer-audit` |
| US offer letter text + work state to Montana/at-will & arbitration lint | `hr-offer-atwill-state-lint` |
| Hire date + annual target bonus % + fiscal year to FY1 prorated payout | `hr-offer-bonus-proration-calc` |
| RSU/option grant shares, cliff & vest cadence to 48-mo share ledger | `hr-offer-equity-vesting-table` |
| Hourly wage, weekly schedule & FTE % to annualized comp parity check | `hr-offer-hourly-fte-convert` |
| Sales AE offer base, OTE & ramp draw to first-year payout schedule | `hr-offer-sales-ote-ramp-math` |
| Sign-on bonus + retention term to monthly/cliff repayment table JSON | `hr-offer-signon-clawback-sched` |
| Part-time FTE % + company holiday calendar to prorated paid holiday hrs | `hr-pto-parttime-holiday-prorate` |
| Employee hire-date anniversary + accrual tiers to period PTO grant | `hr-pto-tenure-tier-stepup` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
