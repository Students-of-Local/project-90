---
name: onet-15458-monitor-meters-flow-gauges-real
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Monitor meters, flow gauges, or other real-time data to ensure proper operation of biofuels production equipment | `onet-15458-monitor-meters-flow-gauges-real` |
| Compile and record operational data on forms or in log books | `onet-15466-compile-record-operational-data-forms` |
| Review logs, datasheets, or reports to ensure adequate production levels and safe production environments or | `onet-15470-review-logs-datasheets-reports-adequate` |
| Prepare reports on biomass plant operations, status, maintenance, and other information | `onet-15472-prepare-reports-biomass-plant-operations` |
| Maintain records of hydroelectric facility operations, maintenance, or repairs | `onet-15512-maintain-records-hydroelectric-facility-operation` |
| Create or enforce hydrostation voltage schedules | `onet-15517-create-enforce-hydrostation-voltage-schedules` |
| Prepare biofuels research and development reports for senior management or technical professionals | `onet-15568-prepare-biofuels-research-development-reports` |
| Develop methods to estimate the efficiency of biomass pretreatments | `onet-15572-develop-methods-estimate-efficiency-biomass` |
| Analyze data from biofuels studies | `onet-15578-analyze-data-biofuels-studies-fluid` |
| Interpret protocols and advise treating physicians | `onet-15588-interpret-protocols-advise-treating-physicians` |
| Track enrollment status of subjects and document dropout information such as dropout causes and subject contact | `onet-15592-track-enrollment-status-subjects-document` |
| Review proposed study protocols to evaluate factors such as sample collection processes, data management plans | `onet-15593-review-proposed-study-protocols-evaluate` |
| Prepare study-related documentation | `onet-15595-prepare-study-documentation-protocol-worksheets` |
| Maintain contact with sponsors to schedule and coordinate site visits or | `onet-15600-maintain-contact-sponsors-schedule-coordinate` |
| Code, evaluate, or interpret collected study data | `onet-15609-code-evaluate-interpret-collected-study` |
| Assess eligibility of potential subjects through methods such as screening interviews, reviews of medical records | `onet-15610-assess-eligibility-potential-subjects-methods` |
| Determine and set product prices | `onet-15707-set-product-prices` |
| Deliver e-mail confirmation of completed transactions and shipment | `onet-15709-deliver-mail-confirmation-completed-transactions` |
| Measure and analyze Web site usage data to maximize search engine returns or refine customer interfaces | `onet-15719-measure-analyze-web-site-usage` |
| Design customer interface of online storefront, using web programming or e-commerce software | `onet-15727-design-customer-interface-online-storefront` |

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
