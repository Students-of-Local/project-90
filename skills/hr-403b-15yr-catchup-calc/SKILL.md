---
name: hr-403b-15yr-catchup-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Nonprofit/school 403(b) tenure + lifetime deferrals to §402(g)(7) cap | `hr-403b-15yr-catchup-calc` |
| Public/nonprofit 457(b) deferrals + retirement window to §457(b) cap | `hr-457b-double-limit-catchup` |
| Union multiemployer H&W trust contribution hours to 1095-C Line 16 2E | `hr-aca-union-multiemployer-2e` |
| Union/plant hourly step-rate roster + hours milestones to step-up list | `hr-comp-hourly-step-progression` |
| Public-sector interview loop + candidate language to certified linguist | `hr-loop-language-interpreter` |
| Social/education hire credentials + CBA table to initial step & lane | `hr-offer-cba-step-placement` |
| Federal/state civil-service resume to KSA competency evidence matrix | `hr-resume-public-sector-ksas` |
| Healthcare/lab N95/respirator roster to OSHA 1910.134 annual fit-test | `hr-safety-resp-fit-test-annual` |
| Civil-service exam score + DD-214 claim to 5-pt/10-pt preference rank | `hr-screen-civil-vet-preference` |
| Teacher/counselor applicant state cert codes to grade/subject match | `hr-screen-edu-credential-tier` |
| Municipal/union layoff seniority list to CBA bumping & 24-mo recall queue | `hr-sep-union-bumping-recall-list` |
| Grant-funded employee payroll + Effort Reports to 2 CFR 200 100% tie | `hr-soc-2cfr200-grant-effort` |
| 501(c)(3)/school employee roster + 403(b) deferral notices to IRS §403(b) | `hr-soc-403b-universal-avail-qa` |
| Paratransit driver roster to wheelchair-securement & CPR renewal gate | `hr-soc-ada-para-transit-driver` |
| AmeriCorps/VISTA member service logs to 1700/900/450h Segal Award QA | `hr-soc-americorps-segal-hours` |
| Seasonal nonprofit camp staff season dates & receipts to FLSA §13(a)(3) | `hr-soc-camp-counselor-flsa-13a3` |
| Clinical social-worker/counselor CEU transcripts to state renewal gate | `hr-soc-ceus-lcsw-lpc-rn-renewal` |
| Early-learning classroom enrollment + teacher punches to state ratio QA | `hr-soc-childcare-age-ratio-grid` |
| Civil-service eligible list scores + interview selection to Rule-of-3 | `hr-soc-civil-rule-of-three` |
| Nonprofit/church minister payroll + board designation to IRC §107 W-2 | `hr-soc-clergy-housing-allowance` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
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
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
