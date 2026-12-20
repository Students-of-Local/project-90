---
name: onet-16305-prepare-administrative-technical-statistical-repo
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare administrative, technical, or statistical reports on traffic-operation matters | `onet-16305-prepare-administrative-technical-statistical-repo` |
| Develop or assist in the development of transportation-related computer software or computer processes | `onet-16308-develop-assist-development-transportation-compute` |
| Prepare project budgets, schedules, or specifications for labor or materials | `onet-16309-prepare-project-budgets-schedules-specifications` |
| Estimate transportation project costs | `onet-16318-estimate-transportation-project-costs` |
| Check construction plans, design calculations, or cost estimations to ensure completeness, accuracy | `onet-16320-check-construction-plans-design-calculations` |
| Verify compliance of developed applications with architectural standards and established practices | `onet-16351-verify-compliance-developed-applications-architec` |
| Document equipment or process details of radio frequency identification device (RFID) technology | `onet-16355-document-equipment-process-details-radio` |
| Analyze radio frequency identification device (RFID)-related supply chain data | `onet-16357-analyze-radio-frequency-identification-device` |
| Test radio frequency identification device (RFID) software to ensure proper functioning | `onet-16359-test-radio-frequency-identification-device` |
| Collect data about existing client hardware, software, networking | `onet-16371-collect-data-about-existing-client` |
| Write, review, or comment on documents, such as proposals, test plans, or procedures | `onet-16372-write-review-comment-documents-proposals` |
| Review health, safety, accident | `onet-16374-review-health-safety-accident-worker` |
| Estimate time or resource requirements for ergonomic or human factors research or development projects | `onet-16377-estimate-time-resource-requirements-ergonomic` |
| Develop or implement research methodologies or statistical analysis plans | `onet-16389-develop-implement-research-methodologies-statisti` |
| Collect data through direct observation of work activities or witnessing the conduct of tests | `onet-16393-collect-data-direct-observation-witnessing` |
| Develop or file intellectual property and patent disclosure or application documents related | `onet-16489-develop-file-intellectual-property-patent` |
| Conduct acceptance tests, vendor-qualification protocols, surveys, audits, corrective-action reviews | `onet-16493-conduct-acceptance-tests-vendor-qualification` |
| Evaluate materials, fabrication methods, joining methods, surface treatments | `onet-16498-evaluate-fabrication-methods-joining-methods` |
| Validate fabrication processes for microelectromechanical systems (MEMS) | `onet-16507-validate-fabrication-microelectromechanical-mems` |
| Conduct harsh environmental testing, accelerated aging, device characterization | `onet-16508-conduct-harsh-environmental-testing-accelerated` |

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
