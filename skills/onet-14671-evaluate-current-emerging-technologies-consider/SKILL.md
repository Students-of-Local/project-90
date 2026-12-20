---
name: onet-14671-evaluate-current-emerging-technologies-consider
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Evaluate current or emerging technologies to consider factors such as cost, portability, compatibility | `onet-14671-evaluate-current-emerging-technologies-consider` |
| Develop or approve project plans, schedules, or budgets | `onet-14680-develop-approve-project-plans-schedules` |
| Develop system engineering, software engineering, system integration, or distributed system architectures | `onet-14682-develop-engineering-software-engineering-integrat` |
| Complete models and simulations | `onet-14688-complete-models-simulations-manual-automated` |
| Develop application-specific software | `onet-14692-develop-application-software` |
| Estimate costs for system or component implementation and operation | `onet-16059-estimate-costs-component-implementation-operation` |
| Prepare system activity and performance reports | `onet-16065-prepare-activity-performance-reports` |
| Document user support activity | `onet-16076-document-user-support-activity-problems` |
| Document technical specifications and operating standards for telecommunications equipment | `onet-16077-document-technical-specifications-operating-stand` |
| Document procedures for hardware and software installation and use | `onet-16078-document-hardware-software-installation-use` |
| Maintain library of model documents, templates, or other reusable knowledge assets | `onet-16135-maintain-library-model-documents-templates` |
| Create or review technical design documentation to ensure the accurate development of reporting solutions | `onet-16137-create-review-technical-design-documentation` |
| Document specifications for business intelligence or information technology reports, dashboards, or other outputs | `onet-16142-document-specifications-business-intelligence-tec` |
| Analyze technology trends to identify markets for future product development or | `onet-16147-analyze-technology-trends-identify-markets` |
| Develop implementation plans that include analyses such as cost-benefit or return on investment (ROI) | `onet-16164-develop-implementation-plans-include-analyses` |
| Prepare project status reports by collecting, analyzing, and summarizing information and trends | `onet-16168-prepare-project-status-reports-collecting` |
| Develop or update project plans | `onet-16170-develop-update-project-plans-technology` |
| Review or evaluate competitive products, film, music, television | `onet-16194-review-evaluate-competitive-products-film` |
| Balance and adjust gameplay experiences to ensure the critical and commercial success of the product | `onet-16199-balance-adjust-gameplay-experiences-critical` |
| Prepare and revise initial game sketches using two- and three-dimensional graphical design software | `onet-16205-prepare-revise-initial-game-sketches` |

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
Example Intake: Maintain library of model documents, templates, or other reusable knowledge assets
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-16135-maintain-library-model-documents-templates","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Prepare and revise initial game sketches using two- and three-dimensional graphical design software
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-16205-prepare-revise-initial-game-sketches","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Evaluate current or emerging technologies to consider factors such as cost, portability, compatibility
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-14671-evaluate-current-emerging-technologies-consider","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
