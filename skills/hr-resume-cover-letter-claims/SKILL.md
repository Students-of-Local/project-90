---
name: hr-resume-cover-letter-claims
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Cover letter prose vs structured resume JSON to unsupported-claim flags | `hr-resume-cover-letter-claims` |
| Leadership resume job blocks to max team size & budget ownership JSON | `hr-resume-management-span-parse` |
| Bilingual EN/ES/FR resume text to language-tagged section blocks JSON | `hr-resume-multilingual-cv-split` |
| R&D candidate CV patent section to USPTO/EP/WO number & status JSON | `hr-resume-patent-inventor-extract` |
| Candidate resume & cover letter URLs to typed link & domain-valid JSON | `hr-resume-portfolio-links-audit` |
| Raw clock punches vs rounded payroll hours to FLSA neutrality proof | `hr-timecard-rounding-bias-audit` |
| Overnight shift punches across Spring/Fall DST switch to exact paid hrs | `hr-timecard-timezone-dst-shift` |
| On-call engineering/clinical rotation history to balanced holiday rota | `hr-wfm-oncall-holiday-fairness` |
| Open shifts list + existing part-time staff to Fair Workweek offer log | `hr-wfm-predictive-right-to-hours` |
| Employee shift-swap request pairs to skill, OT & rest-gap approval | `hr-wfm-shift-swap-eligibility` |
| Analyze corporate intelligence data to identify trends, patterns | `onet-15967-analyze-corporate-intelligence-data-identify` |
| Analyze employment-related data and prepare required reports | `onet-18853-analyze-employment-data-prepare-required` |
| Maintain and update human resources documents | `onet-18863-maintain-update-human-resources-documents` |
| Prepare or maintain employment records related to events | `onet-18866-prepare-maintain-employment-records-events` |
| Schedule or conduct new employee orientations | `onet-18870-schedule-conduct-new-employee-orientations` |
| Evaluate recruitment or selection criteria to ensure conformance to professional, statistical | `onet-18874-evaluate-recruitment-selection-criteria-conforman` |
| Review and evaluate applicant qualifications or eligibility for specified licensing | `onet-18876-review-evaluate-applicant-qualifications-eligibil` |
| Design, plan, organize, or direct orientation and training programs for employees or customers | `onet-20474-design-plan-organize-direct-orientation` |
| Develop and administer compensation programs, such as merit or incentive pay | `onet-23985-develop-administer-compensation-programs-merit` |
| Evaluate job positions, determining classification, exempt or non-exempt status, and salary | `onet-3351-evaluate-job-positions-determining-classification` |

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
