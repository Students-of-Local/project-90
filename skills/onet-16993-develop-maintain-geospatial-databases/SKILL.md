---
name: onet-16993-develop-maintain-geospatial-databases
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Develop or maintain geospatial information databases | `onet-16993-develop-maintain-geospatial-databases` |
| Program and use computers to store, process, and analyze data | `onet-174-program-use-computers-store-process` |
| Conduct validation or qualification tests of new or existing processes, equipment | `onet-18127-conduct-validation-qualification-tests-new` |
| Develop validation master plans, process flow diagrams, test cases, or standard operating procedures | `onet-18129-develop-validation-master-plans-process` |
| Analyze validation test data to determine whether systems or processes have met validation criteria or | `onet-18131-analyze-validation-test-data-whether` |
| Conduct audits of validation or performance qualification processes to ensure compliance | `onet-18132-conduct-audits-validation-performance-qualificati` |
| Create, populate, or maintain databases for tracking validation activities, test results, or validated systems | `onet-18133-create-populate-maintain-databases-tracking` |
| Prepare detailed reports or design statements | `onet-18137-prepare-detailed-reports-design-statements` |
| Analyze, interpret, or create graphical representations of energy data, using engineering software | `onet-18159-analyze-interpret-create-graphical-representation` |
| Estimate costs, production times, or staffing requirements for new designs | `onet-18174-estimate-costs-production-times-staffing` |
| Prepare documentation for new manufacturing processes or engineering procedures | `onet-18178-prepare-documentation-new-manufacturing-engineeri` |
| Prepare reports summarizing information or trends related to manufacturing performance | `onet-18182-prepare-reports-summarizing-trends-manufacturing` |
| Analyze data acquired from aircraft, satellites, or ground-based platforms | `onet-18256-analyze-data-acquired-aircraft-satellites` |
| Develop or build databases for remote sensing or related geospatial project information | `onet-18257-develop-build-databases-remote-sensing` |
| Organize and maintain geospatial data and associated documentation | `onet-18260-organize-maintain-geospatial-data-associated` |
| Design or implement strategies for collection, analysis, or display of geographic data | `onet-18262-design-implement-strategies-collection-analysis` |
| Manage or analyze data obtained from remote sensing systems to obtain meaningful results | `onet-18270-manage-analyze-data-obtained-remote` |
| Monitor quality of remote sensing data collection operations | `onet-18271-monitor-quality-remote-sensing-data` |
| Compare crop yield maps with maps of soil test data, chemical application patterns | `onet-18279-compare-crop-yield-maps-maps` |
| Identify spatial coordinates, using remote sensing and Global Positioning System (GPS) data | `onet-18282-identify-spatial-coordinates-remote-sensing` |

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
Example Intake: Prepare documentation for new manufacturing processes or engineering procedures
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-18178-prepare-documentation-new-manufacturing-engineeri","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Identify spatial coordinates, using remote sensing and Global Positioning System (GPS) data
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-18282-identify-spatial-coordinates-remote-sensing","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Develop or maintain geospatial information databases
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-16993-develop-maintain-geospatial-databases","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
