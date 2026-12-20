---
name: hr-401k-415c-annual-additions
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| EE pre-tax/Roth/after-tax + ER match YTD CSV to IRC §415(c) total limit | `hr-401k-415c-annual-additions` |
| Eligible hire cohort + opt-out log to auto-enroll & 1% annual escalate | `hr-401k-auto-escalate-eaca` |
| YTD 401(k) contributions + employee DOB to §402(g) & age 60-63 cap | `hr-401k-deferral-super-catchup` |
| 401(k) plan loan payoff & amortization feed to payroll deduction sync | `hr-401k-loan-repayment-sched` |
| Mid-year hire prior-job W-2 Box 12 D + current YTD 401(k) to §402(g) cap | `hr-401k-prior-employer-402g` |
| Variable-hour/seasonal punch CSV to 12-mo measurement & stability status | `hr-aca-lookback-stability-calc` |
| FMLA/USERRA/jury-duty unpaid leave hours during ACA lookback to average | `hr-aca-special-unpaid-leave-501h` |
| Employee residence states (CA/NJ/MA/RI/DC) to state 1095 & MA 1099-HC | `hr-aca-state-mandate-ca-nj-ma` |
| IRS AIR 1095-C TIN-mismatch error XML to solicitation-log & 972CG audit | `hr-aca-tin-mismatch-972cg-fix` |
| Year-end W-2 Box 1 wages + mid-year hire months to ACA 2F affordability | `hr-aca-w2-box1-safe-harbor-qa` |
| Small-employer (<20 EE) & CA separations to state mini-COBRA / Cal-COBRA | `hr-cobra-state-mini-calcobra` |
| Remote-work ergonomic/internet allowance plans to taxable vs accountable | `hr-comp-col-stipend-tax-grossup` |
| Recent hire salaries vs incumbent team CSV to inversion/compression QA | `hr-comp-compression-new-vs-vet` |
| Salaried exempt employees CSV + new-year state salary tests to flip/bump | `hr-comp-exempt-floor-jan1-audit` |
| Multi-city/state hourly payroll roster + Jan 1 min-wage table to bump CSV | `hr-comp-minimum-wage-jan1-bump` |
| Employee state wages CSV to CA SDI / NY PFL / WA PFML / MA PFML / CO FAMLI | `hr-tax-state-pfml-sdi-rates` |
| Employee live/work state pairs + non-res certs to reciprocity withholding | `hr-tax-state-reciprocity-qa` |
| Traveling consultant state-day travel log to multi-state wage allocation | `hr-tax-traveling-workday-split` |
| Year-end YTD payroll register CSV to W-2 Box 1/3/5/12/14 accuracy QA | `hr-tax-w2-box-reconcile` |
| Annualized benefit enrollment + payroll CSV to W-2 Box 12 Code DD | `hr-tax-w2-box12-dd-health-cost` |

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
