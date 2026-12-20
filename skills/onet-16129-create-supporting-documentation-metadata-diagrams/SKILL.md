---
name: onet-16129-create-supporting-documentation-metadata-diagrams
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Create supporting documentation | `onet-16129-create-supporting-documentation-metadata-diagrams` |
| Create plans, test files, and scripts for data warehouse testing, ranging from unit to integration testing | `onet-16130-create-plans-test-files-scripts` |
| Create or implement metadata processes and frameworks | `onet-16131-create-implement-metadata-frameworks` |
| Develop data warehouse process models, including sourcing, loading, transformation, and extraction | `onet-16132-develop-data-warehouse-process-models` |
| Design, implement, or operate comprehensive data warehouse systems to balance optimization of data access | `onet-16133-design-implement-operate-comprehensive-data` |
| Maintain or update business intelligence tools, databases, dashboards, systems, or methods | `onet-16139-maintain-update-business-intelligence-tools` |
| Create business intelligence tools or systems, including design of related databases, spreadsheets, or outputs | `onet-16144-create-business-intelligence-tools-design` |
| Collect business intelligence data from available industry reports, public information, field reports | `onet-16146-collect-business-intelligence-data-available` |
| Generate standard or custom reports summarizing business, financial, or economic data for review by executives | `onet-16150-generate-standard-custom-reports-summarizing` |
| Implement scanning or other automated data entry procedures, using imaging devices and document imaging software | `onet-16227-implement-scanning-automated-data-entry` |
| Prepare tables and graphs to present clinical data or results | `onet-16252-prepare-tables-graphs-present-clinical` |
| Develop or implement data analysis algorithms | `onet-16257-develop-implement-data-analysis-algorithms` |
| Design or maintain databases of biological data | `onet-16259-design-maintain-databases-biological-data` |
| Collect data through surveys or experimentation | `onet-16260-collect-data-surveys-experimentation` |
| Analyze archival data, such as birth, death, and disease records | `onet-16261-analyze-archival-data-birth-death` |
| Review clinical or other medical research protocols and recommend appropriate statistical analyses | `onet-16262-review-clinical-medical-research-protocols` |
| Analyze clinical or survey data | `onet-16265-analyze-clinical-survey-data-statistical` |
| Prepare appropriate formatting to data sets as requested | `onet-16268-prepare-formatting-data-sets-requested` |
| Develop technical specifications for data management programming and communicate needs | `onet-16270-develop-technical-specifications-data-management` |
| Develop or select specific software programs for various research scenarios | `onet-16271-develop-select-software-programs-various` |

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
