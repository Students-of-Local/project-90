---
name: onet-1482-analyze-test-results-relation-design
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Analyze test results in relation to design or rated specifications and test objectives | `onet-1482-analyze-test-results-relation-design` |
| Calculate required capacities for equipment of proposed system to obtain specified performance and submit data | `onet-1485-calculate-required-capacities-equipment-proposed` |
| Record test procedures and results, numerical and graphical data | `onet-1486-record-test-results-numerical-graphical` |
| Estimate cost factors including labor and material for purchased and fabricated parts and costs for assembly | `onet-1488-estimate-cost-factors-labor-material` |
| Estimate quantities and cost of materials, equipment, or labor to determine project feasibility | `onet-151-estimate-quantities-cost-equipment-labor` |
| Conduct environmental audits or inspections or investigations of violations | `onet-1514-conduct-environmental-audits-inspections-investiga` |
| Prepare or present public reports on topics such as bid proposals, deeds, environmental impact statements | `onet-152-prepare-present-public-reports-topics` |
| Analyze data to determine validity, quality | `onet-1520-analyze-data-validity-quality-scientific` |
| Monitor and report incidents of infectious diseases to local and state health agencies | `onet-15215-monitor-report-incidents-infectious-diseases` |
| Collect, synthesize, analyze, manage, and report environmental data | `onet-15218-collect-synthesize-analyze-manage-report` |
| Determine data collection methods to be employed in research projects or surveys | `onet-1522-data-collection-methods-employed-research` |
| Process and review environmental permits, licenses, or related materials | `onet-15221-process-review-environmental-permits-licenses` |
| Analyze and interpret geological data, using computer software | `onet-15224-analyze-interpret-geological-data-computer` |
| Prepare charts or graphs from data samples | `onet-1523-prepare-charts-graphs-data-samples` |
| Develop the technical portions of legal documents, administrative orders, or consent decrees | `onet-1524-develop-technical-portions-legal-documents` |
| Develop programs designed to obtain the most productive, non-damaging use of land | `onet-1528-develop-programs-designed-obtain-most` |
| Record test data and prepare reports, summaries, or charts that interpret test results | `onet-1549-record-test-data-prepare-reports` |
| Perform statistical analysis of environmental data | `onet-1562-perform-statistical-analysis-environmental-data` |
| Distribute permits, closure plans, or cleanup plans | `onet-1564-distribute-permits-closure-plans-cleanup` |
| Develop or implement programs for monitoring of environmental pollution or radiation | `onet-1570-develop-implement-programs-monitoring-environmenta` |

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
Example Intake: Determine data collection methods to be employed in research projects or surveys
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-1522-data-collection-methods-employed-research","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Develop or implement programs for monitoring of environmental pollution or radiation
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-1570-develop-implement-programs-monitoring-environmenta","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Analyze test results in relation to design or rated specifications and test objectives
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-1482-analyze-test-results-relation-design","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
