---
name: onet-18071-measure-energy-usage-devices-data
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Measure energy usage with devices such as data loggers, universal data recorders, light meters | `onet-18071-measure-energy-usage-devices-data` |
| Prepare audit reports containing energy analysis results or recommendations for energy cost savings | `onet-18074-prepare-audit-reports-containing-energy` |
| Analyze energy bills, including utility rates or tariffs, to gather historical energy usage data | `onet-18075-analyze-energy-bills-utility-rates` |
| Collect and analyze field data related to energy usage | `onet-18078-collect-analyze-field-data-energy` |
| Compare existing energy consumption levels to normative data | `onet-18079-compare-existing-energy-consumption-levels` |
| Prepare job specification sheets for home energy improvements | `onet-18086-prepare-job-specification-sheets-home` |
| Verify income eligibility of participants in publicly financed weatherization programs | `onet-19563-verify-income-eligibility-participants-publicly` |
| Approve building plans that meet required specifications | `onet-20447-approve-building-plans-meet-required` |
| Estimate cost of completed work or of needed renovations or upgrades | `onet-20449-estimate-cost-completed-renovations-upgrades` |
| Determine schedules, sequences, and assignments for work activities | `onet-2912-schedules-sequences-assignments-priority-quantity` |
| Compute estimates and actual costs of factors such as materials, labor, or outside contractors | `onet-2919-compute-estimates-actual-costs-factors` |
| Interpret specifications, blueprints, or job orders to construct templates and lay out reference points for workers | `onet-2920-interpret-specifications-blueprints-job-orders` |
| Compile operational or personnel records | `onet-2926-compile-operational-personnel-records-time` |
| Develop or implement electronic maintenance programs or computer information management systems | `onet-2931-develop-implement-electronic-maintenance-programs` |
| Examine medical equipment or facility's structural environment and check for proper use of equipment | `onet-3062-examine-medical-equipment-facility-structural` |
| Evaluate technical specifications to identify equipment or systems best suited | `onet-3073-evaluate-technical-specifications-identify-equipme` |
| Compute power and space requirements for installing medical, dental | `onet-3075-compute-power-space-requirements-installing` |
| Record test data and document fabrication techniques on reports | `onet-8447-record-test-data-document-fabrication` |
| Review and interpret plans, blueprints, site layouts, specifications | `onet-871-review-interpret-plans-blueprints-site` |
| Measure dimensions and verify level, alignment | `onet-873-measure-dimensions-verify-level-alignment` |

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
