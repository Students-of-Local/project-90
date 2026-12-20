---
name: onet-21655-identify-evaluate-industry-trends-database
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Identify and evaluate industry trends in database systems to serve as a source of information and advice | `onet-21655-identify-evaluate-industry-trends-database` |
| Review project requests describing database user needs to estimate time and cost required to accomplish project | `onet-21656-review-project-requests-describing-database` |
| Write and code logical and physical database descriptions | `onet-21660-write-code-logical-physical-database` |
| Create Web models or prototypes that include physical, interface, logical, or data models | `onet-21691-create-web-models-prototypes-include` |
| Produce data layers, maps, tables, or reports | `onet-21715-produce-data-layers-maps-tables` |
| Perform geospatial data building, modeling, or analysis | `onet-21722-perform-geospatial-data-building-modeling` |
| Design or coordinate the development of integrated Geographic Information Systems (GIS) spatial or non-spatial | `onet-21723-design-coordinate-development-integrated-geograph` |
| Collect, compile, or integrate Geographic Information Systems (GIS) data | `onet-21727-collect-compile-integrate-geographic-gis` |
| Create, analyze, report, convert, or transfer data, using specialized applications program software | `onet-21731-create-analyze-report-convert-transfer` |
| Develop specialized computer software routines, internet-based Geographic Information Systems (GIS) databases | `onet-21734-develop-specialized-computer-software-routines` |
| Create visual representations of geospatial data | `onet-21737-create-visual-representations-geospatial-data` |
| Apply three-dimensional (3D) or four-dimensional (4D) technologies to geospatial data to allow | `onet-21740-apply-three-dimensional-four-dimensional` |
| Conduct research, data analysis, systems design | `onet-21741-conduct-research-data-analysis-design` |
| Collect stakeholder data to evaluate risk and to develop mitigation strategies | `onet-21745-collect-stakeholder-data-evaluate-risk` |
| Develop policies or requirements for data collection, processing, or reporting | `onet-21791-develop-policies-requirements-data-collection` |
| Design, evaluate, and modify benefits policies to ensure that programs are current, competitive | `onet-3272-design-evaluate-modify-benefits-policies` |
| Review and evaluate new and current programs to determine their efficiency, effectiveness | `onet-5203-review-evaluate-new-current-programs` |
| Collect and analyze survey data, regulatory information | `onet-5207-collect-analyze-survey-data-regulatory` |
| Evaluate curricula, teaching methods, and programs to determine their effectiveness, efficiency, and use | `onet-5222-evaluate-curricula-teaching-methods-programs` |
| Develop plans to safeguard computer files against accidental or unauthorized modification, destruction | `onet-5314-develop-plans-safeguard-computer-files` |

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
Example Intake: Create visual representations of geospatial data
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-21737-create-visual-representations-geospatial-data","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Develop plans to safeguard computer files against accidental or unauthorized modification, destruction
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-5314-develop-plans-safeguard-computer-files","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Identify and evaluate industry trends in database systems to serve as a source of information and advice
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-21655-identify-evaluate-industry-trends-database","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
