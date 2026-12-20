---
name: onet-16782-prepare-summary-statistics-regarding-human
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare summary statistics of information regarding human genomes | `onet-16782-prepare-summary-statistics-regarding-human` |
| Develop new software applications or customize existing applications to meet specific scientific project needs | `onet-16786-develop-new-software-applications-customize` |
| Develop data models and databases | `onet-16787-develop-data-models-databases` |
| Compile data for use in activities | `onet-16791-compile-data-use-gene-expression` |
| Maintain accurate laboratory records and data | `onet-16807-maintain-accurate-laboratory-records-data` |
| Design databases, such as mutagenesis libraries | `onet-16812-design-databases-mutagenesis-libraries` |
| Compile and analyze molecular or cellular experimental data and adjust experimental designs as necessary | `onet-16814-compile-analyze-molecular-cellular-experimental` |
| Design and maintain genetics computer databases | `onet-16824-design-maintain-genetics-computer-databases` |
| Prepare reports or recommendations on transportation planning | `onet-16943-prepare-reports-recommendations-transportation-pl` |
| Produce environmental documents, such as environmental assessments or environmental impact statements | `onet-16944-produce-environmental-documents-environmental-ass` |
| Write technical reports or documentation, such as deviation reports, testing protocols, and trend analyses | `onet-16964-write-technical-reports-documentation-deviation` |
| Prepare or review required method transfer documentation including technical transfer protocols or reports | `onet-16969-prepare-review-required-method-transfer` |
| Monitor testing procedures to ensure that all tests are performed according to established item specifications | `onet-16972-monitor-testing-tests-performed-according` |
| Interpret test results, compare them to established specifications and control limits | `onet-16974-interpret-test-results-compare-them` |
| Complete documentation needed to support testing procedures | `onet-16977-complete-documentation-support-testing-data` |
| Maintain records of survey data | `onet-16982-maintain-records-survey-data` |
| Document methods used and write technical reports containing information collected | `onet-16983-document-methods-used-write-technical` |
| Evaluate remote sensing project requirements to determine the types of equipment or computer software necessary | `onet-16992-evaluate-remote-sensing-project-requirements` |
| Calculate latitudes, longitudes, angles, areas, or other information for mapmaking | `onet-22115-calculate-latitudes-longitudes-angles-areas` |
| Prepare cost estimates for mapping projects | `onet-22127-prepare-cost-estimates-mapping-projects` |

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
Example Intake: Write technical reports or documentation, such as deviation reports, testing protocols, and trend analyses
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-16964-write-technical-reports-documentation-deviation","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Prepare cost estimates for mapping projects
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-22127-prepare-cost-estimates-mapping-projects","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Prepare summary statistics of information regarding human genomes
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-16782-prepare-summary-statistics-regarding-human","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
