---
name: onet-730-monitor-insurance-claims-they-settled
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare comprehensive interpretive reports of findings | `onet-17242-prepare-comprehensive-interpretive-reports-findin` |
| Document the performance, interpretation, or outcomes of all procedures performed | `onet-17248-document-performance-interpretation-outcomes-perf` |
| Input details of specimens into logs or computer systems | `onet-17392-input-details-specimens-logs-computer` |
| Document specimens by verifying patients' and specimens' information | `onet-17401-document-specimens-verifying-patients-specimens` |
| Collect and compile data to document clients' performance or assess program quality | `onet-17534-collect-compile-data-document-clients` |
| Document clients' progress toward meeting established treatment objectives | `onet-17535-document-clients-progress-toward-meeting` |
| Prepare charts, graphs, or other visual displays to communicate clients' performance information | `onet-17540-prepare-charts-graphs-visual-displays` |
| Enter data from analysis of medical tests or clinical results into computer for storage | `onet-1889-enter-data-analysis-medical-tests` |
| Analyze the results of tests or experiments to ensure conformity to specifications | `onet-1904-analyze-results-tests-experiments-conformity` |
| Analyze and record test data to issue reports that use charts, graphs, or narratives | `onet-1905-analyze-record-test-data-issue` |
| Evaluate laboratory safety procedures to ensure compliance with standards or to make improvements as needed | `onet-20388-evaluate-laboratory-safety-compliance-standards` |
| Input details of specimen processing, analysis | `onet-20568-input-details-specimen-processing-analysis` |
| Test dosage evaluation instruments and survey meters to ensure they are operating properly | `onet-22744-test-dosage-evaluation-instruments-survey` |
| Monitor insurance claims to ensure they are settled equitably for both the client and the insurer | `onet-730-monitor-insurance-claims-they-settled` |
| Study economic and statistical data in area of specialization, such as finance, labor, or agriculture | `onet-7536-study-economic-statistical-data-area` |
| Calculate and quote rates for tours, stocks, insurance policies, or other products or services | `onet-756-calculate-quote-rates-tours-stocks` |
| Complete insurance or other claim forms | `onet-788-complete-insurance-claim-forms` |
| Schedule benefits claimants for adjudication interviews to address questions of eligibility | `onet-9740-schedule-benefits-claimants-adjudication-interview` |
| Monitor the payments of benefits throughout the duration of a claim | `onet-9745-monitor-payments-benefits-throughout-duration` |
| Assemble and issue required documentation, such as tickets, travel insurance policies, or itineraries | `onet-9753-assemble-issue-required-documentation-tickets` |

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
Example Intake: Evaluate laboratory safety procedures to ensure compliance with standards or to make improvements as needed
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-20388-evaluate-laboratory-safety-compliance-standards","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Assemble and issue required documentation, such as tickets, travel insurance policies, or itineraries
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-9753-assemble-issue-required-documentation-tickets","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Prepare comprehensive interpretive reports of findings
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-17242-prepare-comprehensive-interpretive-reports-findin","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
