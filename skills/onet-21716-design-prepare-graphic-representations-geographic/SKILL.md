---
name: onet-21716-design-prepare-graphic-representations-geographic
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Design or prepare graphic representations of Geographic Information Systems (GIS) data | `onet-21716-design-prepare-graphic-representations-geographic` |
| Maintain or modify existing Geographic Information Systems (GIS) databases | `onet-21717-maintain-modify-existing-geographic-gis` |
| Perform computer programming, data analysis | `onet-21719-perform-computer-programming-data-analysis` |
| Enter data into Geographic Information Systems (GIS) databases | `onet-21720-enter-data-geographic-gis-databases` |
| Review existing or incoming data for currency, accuracy, usefulness, quality, or completeness of documentation | `onet-21721-review-existing-incoming-data-currency` |
| Write and execute scripts to automate tasks, such as parsing large data files | `onet-21802-write-execute-scripts-automate-tasks` |
| Design and implement dashboard and data visualizations to meet customer reporting needs | `onet-21810-design-implement-dashboard-data-visualizations` |
| Design and implement data repositories to integrate data | `onet-21811-design-implement-data-repositories-integrate` |
| Analyze, manipulate, or process large sets of data using statistical software | `onet-21823-analyze-manipulate-process-large-sets` |
| Compare models using statistical performance metrics, such as loss functions or proportion of explained variance | `onet-21827-compare-models-statistical-performance-metrics` |
| Create graphs, charts, or other visualizations to convey the results of data analysis using specialized software | `onet-21828-create-graphs-charts-visualizations-convey` |
| Design surveys, opinion polls, or other instruments to collect data | `onet-21830-design-surveys-opinion-polls-instruments` |
| Identify business problems or management objectives that can be addressed through data analysis | `onet-21831-identify-business-problems-management-objectives` |
| Identify solutions to business problems | `onet-21833-identify-solutions-business-problems-budgeting` |
| Test, validate, and reformulate models to ensure accurate prediction of outcomes of interest | `onet-21837-test-validate-reformulate-models-accurate` |
| Analyze data to determine premium rates required and cash reserves and liabilities necessary | `onet-24015-analyze-data-premium-rates-required` |
| Analyze information processing or computation needs and plan and design computer systems | `onet-3474-analyze-processing-computation-needs-plan` |
| Analyze statistical information to estimate mortality, accident, sickness, disability, and retirement rates | `onet-3501-analyze-statistical-estimate-mortality-accident` |
| Perform computations and apply methods of numerical analysis to data | `onet-7370-perform-computations-apply-methods-numerical` |
| Develop mathematical or statistical models of phenomena to be used for analysis or for computational simulation | `onet-7371-develop-mathematical-statistical-models-phenomena` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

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
