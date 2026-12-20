---
name: hr-sep-fsa-underspent-cobra
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Terminated employee Healthcare FSA YTD ledger to COBRA eligibility QA | `hr-sep-fsa-underspent-cobra` |
| Executive/garden-leave notice agreements to active-status payroll run | `hr-sep-garden-leave-payroll` |
| Terminated option holders CSV to 90-day ISO post-term exercise expiry | `hr-sep-iso-90d-ptew-expiry` |
| Separation agreement templates to NLRB McLaren Macomb confidentiality QA | `hr-sep-nlrb-mclaren-lint` |
| NY terminated employees CSV to Labor Law §195(6) 5-working-day notice | `hr-sep-ny-6day-benefit-notice` |
| WA non-exempt hours worked CSV to 1h/40h sick leave & 40h carryover | `hr-sick-wa-unlimited-accrual` |
| Short-term disability claims CSV to 7/14-day elimination & PTO bridge | `hr-std-elimination-salary-coord` |
| YTD FICA wages crossing $200,000 threshold to 0.9% Additional Medicare | `hr-tax-addl-medicare-200k` |
| Denver/Aurora/Greenwood Village monthly work CSV to CO OPT head tax | `hr-tax-co-opt-head-tax-split` |
| Remote worker home-vs-assigned-office states to convenience-rule audit | `hr-tax-convenience-rule-audit` |
| F-1/J-1 OPT/CPT visa entry year & payroll log to IRC §3121(b)(19) FICA | `hr-tax-f1-j1-fica-exempt-audit` |
| Expat physical-presence day calendar + payroll to §911 Form 673 check | `hr-tax-foreign-earned-911-audit` |
| Spot-award gift cards & cash prizes CSV to zero-de-minimis payroll tax | `hr-tax-imputed-giftcard-deminimis` |
| Basic + supplemental employer-paid life >$50k to IRC §79 Table I tax | `hr-tax-imputed-life-gtl-sec79` |
| Kentucky employee county/city work logs to KY occupational license tax | `hr-tax-ky-local-occ-license` |
| Nonresident alien employee payroll + Form 8233 to Notice 1392 add-back | `hr-tax-nra-notice1392-treaty` |
| Ohio employee work/live municipality & JEDD logs to RITA/CCA tax split | `hr-tax-ohio-municipal-jedd` |
| Oregon payroll ZIPs + employee wages to OR Statewide Transit & TriMet | `hr-tax-or-transit-trmet-ltd` |
| Pennsylvania employee home/work PSD codes to Act 32 EIT higher-rate tax | `hr-tax-pa-act32-eit-psd-match` |
| Pennsylvania municipal Local Services Tax CSV to $1/wk & $12k exemption | `hr-tax-pa-lst-52-pro-rata` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: F-1/J-1 OPT/CPT visa entry year & payroll log to IRC §3121(b)(19) FICA
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"hr-tax-f1-j1-fica-exempt-audit","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Pennsylvania municipal Local Services Tax CSV to $1/wk & $12k exemption
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"hr-tax-pa-lst-52-pro-rata","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Terminated employee Healthcare FSA YTD ledger to COBRA eligibility QA
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"hr-sep-fsa-underspent-cobra","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
