---
name: onet-16834-evaluate-genetic-data-performing-mathematical
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Evaluate genetic data by performing appropriate mathematical or statistical calculations and analyses | `onet-16834-evaluate-genetic-data-performing-mathematical` |
| Design sampling plans or coordinate the field collection of samples such as tissue specimens | `onet-16836-design-sampling-plans-coordinate-field` |
| Create or use statistical models for the analysis of genetic data | `onet-16837-create-use-statistical-models-analysis` |
| Write reports or academic papers to communicate findings of climate-related studies | `onet-16841-write-reports-academic-papers-communicate` |
| Prepare grant applications to obtain funding for programs related to climate change, environmental management | `onet-16845-prepare-grant-applications-obtain-funding` |
| Develop, or contribute to the development of, educational or outreach programs on the environment or climate change | `onet-16847-develop-contribute-development-educational-outrea` |
| Prepare study reports, memoranda, briefs, testimonies | `onet-16850-prepare-study-reports-memoranda-briefs` |
| Develop environmental restoration project schedules and budgets | `onet-16856-develop-environmental-restoration-project-schedul` |
| Create diagrams to communicate environmental remediation planning | `onet-16858-create-diagrams-communicate-environmental-remedia` |
| Identify environmental mitigation alternatives, ensuring compliance with applicable standards, laws, or regulations | `onet-16867-identify-environmental-mitigation-alternatives-en` |
| Create environmental models or simulations | `onet-16868-create-environmental-models-simulations-geographi` |
| Forecast future status or condition of ecosystems | `onet-16895-forecast-future-status-condition-ecosystems` |
| Conduct applied research on the effects of industrial processes on the protection, restoration, inventory | `onet-16896-conduct-applied-research-effects-industrial` |
| Write technical documents or academic articles to communicate study results or economic forecasts | `onet-16902-write-technical-documents-academic-articles` |
| Write social, legal, or economic impact statements to inform decision makers for natural resource policies | `onet-16903-write-social-legal-economic-impact` |
| Develop systems for collecting, analyzing, and interpreting environmental and economic data | `onet-16906-develop-collecting-analyzing-interpreting-environ` |
| Develop environmental research project plans | `onet-16908-develop-environmental-research-project-plans` |
| Prepare or review engineering studies or specifications | `onet-16934-prepare-review-engineering-studies-specifications` |
| Analyze information from traffic counting programs | `onet-16941-analyze-traffic-counting-programs` |
| Review development plans for transportation system effects, infrastructure requirements | `onet-16942-review-development-plans-transportation-effects` |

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
Example Intake: Create environmental models or simulations
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-16868-create-environmental-models-simulations-geographi","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Review development plans for transportation system effects, infrastructure requirements
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-16942-review-development-plans-transportation-effects","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Evaluate genetic data by performing appropriate mathematical or statistical calculations and analyses
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-16834-evaluate-genetic-data-performing-mathematical","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
