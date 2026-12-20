---
name: onet-12305-monitor-record-switchboard-control-board
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Monitor and record switchboard or control board readings | `onet-12305-monitor-record-switchboard-control-board` |
| Calculate load estimates or equipment requirements to determine required control settings | `onet-12308-calculate-load-estimates-equipment-requirements` |
| Record and compile operational data | `onet-12309-record-compile-operational-data-chart` |
| Implement energy schedules, including real-time transmission reservations or schedules | `onet-12312-implement-energy-schedules-real-time` |
| Record and compile operational data by completing and maintaining forms, logs, or reports | `onet-12324-record-compile-operational-data-completing` |
| Prepare technical drawings, specifications of electrical systems | `onet-1358-prepare-technical-drawings-specifications-electric` |
| Analyze statistical data and product specifications | `onet-1391-analyze-statistical-data-product-specifications` |
| Read blueprints and specifications to determine component parts and assembly sequences of electromechanical units | `onet-13949-read-blueprints-specifications-component-parts` |
| Record or oversee recording of information | `onet-1403-record-oversee-recording-currency-engineering` |
| Evaluate precision and accuracy of production and testing equipment and engineering drawings | `onet-1407-evaluate-precision-accuracy-production-testing` |
| Read and interpret blueprints, technical drawings, schematics, or computer-generated reports | `onet-1411-read-interpret-blueprints-technical-drawings` |
| Record, review, and compile operations records, test results, and gauge readings such as temperatures, pressures | `onet-14290-record-review-compile-operations-records` |
| Calculate gas ratios to detect deviations from specifications, using testing apparatus | `onet-14302-calculate-gas-ratios-detect-deviations` |
| Draft detailed dimensional drawings and design layouts for projects to ensure conformance to specifications | `onet-1462-draft-detailed-dimensional-drawings-design` |
| Read and review project blueprints and structural specifications | `onet-1464-read-review-project-blueprints-structural` |
| Review project instructions and blueprints to ascertain test specifications, procedures, and objectives | `onet-1476-review-project-instructions-blueprints-ascertain` |
| Assign polish, symmetry, and clarity grades to stones, according to established grading systems | `onet-15093-assign-polish-symmetry-clarity-grades` |
| Estimate wholesale and retail value of gems, following pricing guides, market fluctuations | `onet-15094-estimate-wholesale-retail-value-gems` |
| Measure sizes of stones' bore holes and cuts to ensure adherence to specifications | `onet-15106-measure-sizes-stones-bore-holes` |
| Prepare final project layout drawings that include details such as stress calculations | `onet-16310-prepare-final-project-layout-drawings` |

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
Example Intake: Read and interpret blueprints, technical drawings, schematics, or computer-generated reports
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-1411-read-interpret-blueprints-technical-drawings","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Prepare final project layout drawings that include details such as stress calculations
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-16310-prepare-final-project-layout-drawings","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Monitor and record switchboard or control board readings
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-12305-monitor-record-switchboard-control-board","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
