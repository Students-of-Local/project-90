---
name: onet-23627-compute-costs-labor-production-costs
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Compute costs of labor and materials to determine production costs of products and articles | `onet-23627-compute-costs-labor-production-costs` |
| Examine assembled or finished products to ensure conformance to specifications | `onet-23628-examine-assembled-finished-products-conformance` |
| Determine appraised values of diamonds and other gemstones based on price guides, market fluctuations | `onet-23634-appraised-values-diamonds-gemstones-price` |
| Write or modify design specifications such as the metal contents and weights of items | `onet-23637-write-modify-design-specifications-metal` |
| Record the weights and processing times of finished pieces | `onet-23640-record-weights-processing-times-finished` |
| Program computer numerical control machines | `onet-23998-program-computer-numerical-control-machines` |
| Read worker logs, product processing sheets | `onet-3668-read-worker-logs-product-processing` |
| Compile and evaluate statistical data to determine and maintain quality and reliability of products | `onet-3672-compile-evaluate-statistical-data-maintain` |
| Design agricultural machinery components and equipment, using computer-aided design (CAD) technology | `onet-5326-design-agricultural-machinery-components-equipment` |
| Prepare reports, sketches, working drawings, specifications, proposals, and budgets for proposed sites or systems | `onet-5336-prepare-reports-sketches-working-drawings` |
| Prepare necessary criteria, procedures, reports | `onet-5355-prepare-criteria-reports-plans-successful` |
| Read prescriptions or specifications and examine models or impressions | `onet-7133-read-prescriptions-specifications-examine-models` |
| Test appliances for conformance to specifications and accuracy of occlusion, using articulators and micrometers | `onet-7135-test-appliances-conformance-specifications-accurac` |
| Specify power supply requirements and configuration | `onet-7403-specify-power-supply-requirements-configuration` |
| Read and analyze charts, work orders, production schedules | `onet-8452-read-analyze-charts-orders-production` |
| Maintain operations data, such as time, production, and cost records | `onet-8460-maintain-operations-data-time-production` |
| Determine standards, budgets, production goals, and rates | `onet-8462-standards-budgets-production-goals-rates` |
| Calculate labor and equipment requirements and production specifications, using standard formulas | `onet-8466-calculate-labor-equipment-requirements-production` |
| Verify dimensions, alignments, and clearances of finished parts for conformance to specifications | `onet-8490-verify-dimensions-alignments-clearances-finished` |
| Develop and design new tools and dies, using computer-aided design software | `onet-8504-develop-design-new-tools-dies` |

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
Example Intake: Prepare necessary criteria, procedures, reports
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-5355-prepare-criteria-reports-plans-successful","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Develop and design new tools and dies, using computer-aided design software
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-8504-develop-design-new-tools-dies","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Compute costs of labor and materials to determine production costs of products and articles
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-23627-compute-costs-labor-production-costs","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
