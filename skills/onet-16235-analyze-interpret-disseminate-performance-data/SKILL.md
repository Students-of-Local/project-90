---
name: onet-16235-analyze-interpret-disseminate-performance-data
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Analyze, interpret, or disseminate system performance data | `onet-16235-analyze-interpret-disseminate-performance-data` |
| Prepare statistical data for inclusion in reports to data monitoring committees, federal regulatory agencies | `onet-16244-prepare-statistical-data-inclusion-reports` |
| Determine project plans, timelines, or technical objectives for statistical aspects of biological research studies | `onet-16247-project-plans-timelines-technical-objectives` |
| Write program code to analyze data with statistical analysis software | `onet-16249-write-program-code-analyze-data` |
| Write detailed analysis plans and descriptions of analyses and findings for research protocols or reports | `onet-16250-write-detailed-analysis-plans-descriptions` |
| Write work instruction manuals, data capture guidelines, or standard operating procedures | `onet-16273-write-instruction-manuals-data-capture` |
| Track the flow of work forms, including in-house data flow or electronic forms transfer | `onet-16274-track-flow-forms-house-data` |
| Prepare data analysis listings and activity, performance, or progress reports | `onet-16277-prepare-data-analysis-listings-activity` |
| Perform quality control audits to ensure accuracy, completeness, or proper usage of clinical systems and data | `onet-16278-perform-quality-control-audits-accuracy` |
| Monitor work productivity or quality to ensure compliance with standard operating procedures | `onet-16279-monitor-productivity-quality-compliance-standard` |
| Generate data queries, based on validation checks or errors and omissions identified during data entry | `onet-16280-generate-data-queries-validation-checks` |
| Design and validate clinical databases, including designing or testing logic checks | `onet-16281-design-validate-clinical-databases-designing` |
| Analyze clinical data using appropriate statistical tools | `onet-16283-analyze-clinical-data-statistical-tools` |
| Process clinical data, including receipt, entry, verification, or filing of information | `onet-16284-process-clinical-data-receipt-entry` |
| Develop project-specific data management plans that address areas such as coding, reporting, or transfer of data | `onet-16285-develop-project-data-management-plans` |
| Prepare and structure data warehouses for storing data | `onet-21101-prepare-structure-data-warehouses-storing` |
| Test changes to database applications or systems | `onet-21651-test-changes-database-applications` |
| Develop data model describing data elements and their use, following procedures and using pen | `onet-21652-develop-data-model-describing-data` |
| Develop methods for integrating different products so they work properly together | `onet-21653-develop-methods-integrating-different-products` |
| Establish and calculate optimum values for database parameters, using manuals and calculators | `onet-21654-establish-calculate-optimum-values-database` |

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
Example Intake: Generate data queries, based on validation checks or errors and omissions identified during data entry
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-16280-generate-data-queries-validation-checks","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Establish and calculate optimum values for database parameters, using manuals and calculators
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-21654-establish-calculate-optimum-values-database","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Analyze, interpret, or disseminate system performance data
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-16235-analyze-interpret-disseminate-performance-data","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
