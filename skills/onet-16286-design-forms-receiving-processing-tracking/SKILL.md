---
name: onet-16286-design-forms-receiving-processing-tracking
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Design forms for receiving, processing, or tracking data | `onet-16286-design-forms-receiving-processing-tracking` |
| Develop or maintain applications that process biologically based data into searchable databases | `onet-17706-develop-maintain-applications-process-biologicall` |
| Enter or retrieve information from structural databases, protein sequence motif databases, mutation databases | `onet-17707-enter-retrieve-structural-databases-protein` |
| Analyze or manipulate bioinformatics data using software packages, statistical applications | `onet-17709-analyze-manipulate-bioinformatics-data-software` |
| Create data management or error-checking procedures and user manuals | `onet-17711-create-data-management-error-checking` |
| Design or implement web-based tools for querying large-scale biological databases | `onet-17712-design-implement-web-tools-querying` |
| Develop or apply data mining and machine learning algorithms | `onet-17713-develop-apply-data-mining-machine` |
| Document all database changes, modifications, or problems | `onet-17714-document-database-changes-modifications-problems` |
| Write computer programs or scripts to be used in querying databases | `onet-17720-write-computer-programs-scripts-used` |
| Conduct quality analyses of data inputs and resulting analyses or predictions | `onet-17721-conduct-quality-analyses-data-inputs` |
| Design, develop, select, test, implement, and evaluate new or modified informatics solutions, data structures | `onet-18088-design-develop-select-test-implement` |
| Develop, implement, or evaluate health information technology applications, tools, processes | `onet-18093-develop-implement-evaluate-health-technology` |
| Analyze and interpret patient, nursing, or information systems data to improve nursing services | `onet-18094-analyze-interpret-patient-nursing-data` |
| Identify, collect, record, or analyze data relevant to the nursing care of patients | `onet-18101-identify-collect-record-analyze-data` |
| Monitor and analyze network performance and reports on data input or output to detect problems | `onet-18979-monitor-analyze-network-performance-reports` |
| Analyze network data to determine network usage, disk space availability, or server function | `onet-18989-analyze-network-data-network-usage` |
| Evaluate local area network (LAN) or wide area network (WAN) performance data | `onet-18994-evaluate-local-area-network-lan` |
| Report results of statistical analyses in peer-reviewed papers and technical manuals | `onet-20192-report-results-statistical-analyses-peer` |
| Develop software applications or programming for statistical modeling and graphic analysis | `onet-20193-develop-software-applications-programming-statist` |
| Determine whether statistical methods are appropriate, based on user needs or research questions of interest | `onet-21100-whether-statistical-methods-user-needs` |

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
Example Intake: Design, develop, select, test, implement, and evaluate new or modified informatics solutions, data structures
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-18088-design-develop-select-test-implement","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Determine whether statistical methods are appropriate, based on user needs or research questions of interest
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-21100-whether-statistical-methods-user-needs","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Design forms for receiving, processing, or tracking data
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-16286-design-forms-receiving-processing-tracking","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
