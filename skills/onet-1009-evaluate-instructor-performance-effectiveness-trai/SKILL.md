---
name: onet-1009-evaluate-instructor-performance-effectiveness-trai
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Evaluate instructor performance and the effectiveness of training programs | `onet-1009-evaluate-instructor-performance-effectiveness-trai` |
| Develop and organize training manuals, multimedia visual aids, and other educational materials | `onet-1013-develop-organize-training-manuals-multimedia` |
| Analyze training needs to develop new training programs or modify and improve existing programs | `onet-1015-analyze-training-needs-develop-new` |
| Prepare reports of selection, survey, or other statistics and recommendations for corrective action | `onet-10870-prepare-reports-selection-survey-statistics` |
| Assign duties to workers, and schedule shifts | `onet-1106-assign-duties-schedule-shifts` |
| Write project proposals, grant applications, or other documents to pursue funding for environmental initiatives | `onet-15371-write-project-proposals-grant-applications` |
| Monitor and evaluate effectiveness of sustainability programs | `onet-15382-monitor-evaluate-effectiveness-sustainability-pro` |
| Audit and inspect subcontractor facilities including external laboratories | `onet-15412-audit-inspect-subcontractor-facilities-external` |
| Review and update standard operating procedures or quality assurance manuals | `onet-15415-review-update-standard-operating-quality` |
| Produce reports regarding nonconformance of products or processes, daily production quality, root cause analyses | `onet-15416-produce-reports-regarding-nonconformance-products` |
| Schedule subjects for appointments, procedures, or inpatient stays as required by study protocols | `onet-15612-schedule-subjects-appointments-inpatient-stays` |
| Compile water resource data, using geographic information systems (GIS) or global position systems (GPS) software | `onet-15619-compile-water-resource-data-geographic` |
| Compile and maintain documentation on the health of a body of water | `onet-15620-compile-maintain-documentation-health-body` |
| Develop, implement, or monitor security valuation policies | `onet-15664-develop-implement-monitor-security-valuation` |
| Develop or direct development of offering documents or marketing materials | `onet-15673-develop-direct-development-offering-documents` |
| Perform cash audits and deposit investigations to fully account for store cash | `onet-15782-perform-cash-audits-deposit-investigations` |
| Monitor and review paperwork procedures and systems to prevent error-related shortages | `onet-15784-monitor-review-paperwork-prevent-error` |
| Maintain databases such as bad check logs, reports on multiple offenders, and alarm activation lists | `onet-15785-maintain-databases-bad-check-logs` |
| Maintain documentation of all loss prevention activity | `onet-15796-maintain-documentation-loss-prevention-activity` |
| Assess security needs across locations to ensure proper deployment of loss prevention resources | `onet-15802-assess-security-needs-across-locations` |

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
Example Intake: Schedule subjects for appointments, procedures, or inpatient stays as required by study protocols
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-15612-schedule-subjects-appointments-inpatient-stays","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Assess security needs across locations to ensure proper deployment of loss prevention resources
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-15802-assess-security-needs-across-locations","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Evaluate instructor performance and the effectiveness of training programs
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-1009-evaluate-instructor-performance-effectiveness-trai","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
