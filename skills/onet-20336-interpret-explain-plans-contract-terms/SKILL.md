---
name: onet-20336-interpret-explain-plans-contract-terms
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Interpret and explain plans and contract terms to representatives of the owner or developer | `onet-20336-interpret-explain-plans-contract-terms` |
| Prepare staff work schedules and assign specific duties | `onet-20701-prepare-staff-schedules-assign-duties` |
| Schedule or manage staff, such as volunteer usher corps | `onet-20768-schedule-manage-staff-volunteer-usher` |
| Monitor employees' work schedules and attendance for payroll purposes | `onet-20842-monitor-employees-schedules-attendance-payroll` |
| Create school improvement plans, using student performance data | `onet-21040-create-school-improvement-plans-student` |
| Prepare reports on academic or institutional data | `onet-21042-prepare-reports-academic-institutional-data` |
| Analyze marketing or sales trends to forecast future conditions | `onet-21217-analyze-marketing-sales-trends-forecast` |
| Draft speeches for company executives and arrange interviews and other forms of contact for them | `onet-21232-draft-speeches-company-executives-arrange` |
| Evaluate advertising and promotion programs for compatibility with public relations efforts | `onet-21234-evaluate-advertising-promotion-programs-compatibi` |
| Evaluate advertising and promotion programs for compatibility with fundraising efforts | `onet-21256-evaluate-advertising-promotion-programs-compatibi` |
| Monitor permit requirements for updates | `onet-21336-monitor-permit-requirements-updates` |
| Prepare reports on operations and system productivity or efficiency | `onet-21338-prepare-reports-operations-productivity-efficienc` |
| Develop and document standard and emergency operating procedures for receiving, handling, storing, shipping | `onet-21347-develop-document-standard-emergency-operating` |
| Monitor operations to ensure that staff members comply with administrative policies and procedures, safety rules | `onet-21348-monitor-operations-staff-members-comply` |
| Prepare management recommendations, such as proposed fee and tariff increases or schedule changes | `onet-21354-prepare-management-recommendations-proposed-fee` |
| Prepare reports required by state and federal laws | `onet-21378-prepare-reports-required-state-federal` |
| Evaluate marketing or sales alternatives for products | `onet-21395-evaluate-marketing-sales-alternatives-products` |
| Calculate and record department expenses and revenue | `onet-21402-calculate-record-department-expenses-revenue` |
| Write and present strategies for recreational facility programming using customer or employee data | `onet-21415-write-present-strategies-recreational-facility` |
| Develop or update project plans including information such as objectives, technologies, schedules, funding | `onet-21466-develop-update-project-plans-objectives` |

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
