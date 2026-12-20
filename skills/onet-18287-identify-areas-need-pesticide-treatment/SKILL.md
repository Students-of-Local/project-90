---
name: onet-18287-identify-areas-need-pesticide-treatment
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Identify areas in need of pesticide treatment by analyzing geospatial data | `onet-18287-identify-areas-need-pesticide-treatment` |
| Create, layer, and analyze maps showing precision agricultural data | `onet-18289-create-layer-analyze-maps-showing` |
| Document and maintain records of precision agriculture information | `onet-18295-document-maintain-records-precision-agriculture` |
| Evaluate chemical equipment and processes to identify ways to optimize performance or to ensure compliance | `onet-18472-evaluate-chemical-equipment-identify-ways` |
| Write documents describing protocols, policies, standards for use, maintenance, and repair of medical equipment | `onet-18604-write-documents-describing-protocols-policies` |
| Estimate production costs, cost saving methods | `onet-18607-estimate-production-costs-cost-saving` |
| Prepare technical and research reports | `onet-18613-prepare-technical-research-reports-environmental` |
| Review reports and proposals | `onet-18614-review-reports-proposals-relating-land` |
| Check for, and ensure compliance with, environmental laws | `onet-18616-check-compliance-environmental-laws-notify` |
| Interpret test results and prepare psychological reports for teachers, administrators, and parents | `onet-18619-interpret-test-results-prepare-psychological` |
| Prepare requests for proposals or statements of work | `onet-189-prepare-requests-proposals-statements` |
| Evaluate construction project materials for compliance with environmental standards | `onet-19615-evaluate-construction-project-compliance-environm` |
| Design electrical systems or components that minimize electric energy requirements | `onet-19617-design-electrical-components-minimize-electric` |
| Research or develop new green electronics technologies | `onet-19623-research-develop-new-green-electronics` |
| Write reports or articles for Web sites or newsletters related to environmental engineering issues | `onet-19626-write-reports-articles-web-sites` |
| Develop specifications for vehicles powered by alternative fuels or alternative power methods | `onet-19636-develop-specifications-vehicles-powered-alternati` |
| Analyze the financial impacts of sustainable manufacturing processes or sustainable product manufacturing | `onet-19649-analyze-financial-impacts-sustainable-manufacturi` |
| Design or redesign optical fibers to minimize energy loss | `onet-19663-design-redesign-optical-fibers-minimize` |
| Design robotics applications for manufacturers of green products | `onet-19668-design-robotics-applications-manufacturers-green` |
| Evaluate industrial operations for compliance with permits or regulations related to the generation, storage | `onet-19692-evaluate-industrial-operations-compliance-permits` |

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
