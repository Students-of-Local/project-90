---
name: onet-5228-review-interpret-government-codes-develop
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Review and interpret government codes, and develop programs to ensure adherence to codes and facility safety | `onet-5228-review-interpret-government-codes-develop` |
| Determine the scope of educational program offerings | `onet-5234-scope-educational-program-offerings-prepare` |
| Determine course schedules | `onet-5245-course-schedules-coordinate-teaching-assignments` |
| Review registration statistics, and consult with faculty officials to develop registration policies | `onet-5255-review-registration-statistics-consult-faculty` |
| Prepare employee work schedules | `onet-5264-prepare-employee-schedules` |
| Develop client relationships and communicate with clients to explain proposals, present research findings | `onet-7204-develop-client-relationships-communicate-clients` |
| Design or coordinate successive phases of problem analysis, solution proposals, or testing | `onet-7207-design-coordinate-successive-phases-problem` |
| Review project activities and prepare and review research, testing, or operational reports | `onet-7208-review-project-prepare-review-research` |
| Prepare emergency situation status reports that describe response and recovery efforts, needs | `onet-7260-prepare-emergency-situation-status-reports` |
| Apply for federal funding for emergency-management-related needs | `onet-7272-apply-federal-funding-emergency-management` |
| Analyze data gathered and develop solutions or alternative methods of proceeding | `onet-7277-analyze-data-gathered-develop-solutions` |
| Document findings of study and prepare recommendations for implementation of new systems, procedures | `onet-7282-document-findings-study-prepare-recommendations` |
| Design, evaluate, recommend, and approve changes of forms and reports | `onet-7284-design-evaluate-recommend-approve-changes` |
| Monitor competitors' sales activities by following their advertisements in newspapers or other media | `onet-79-monitor-competitors-sales-following-advertisements` |
| Prepare film inspection reports, attendance sheets, and log books | `onet-8048-prepare-film-inspection-reports-attendance` |
| Review reports submitted by staff members to recommend approval or to suggest changes | `onet-8830-review-reports-submitted-staff-members` |
| Establish departmental responsibilities and coordinate functions among departments and sites | `onet-8835-establish-departmental-responsibilities-coordinate` |
| Develop or implement product-marketing strategies, including advertising campaigns or sales promotions | `onet-945-develop-implement-product-marketing-strategies` |
| Develop pricing strategies, balancing firm objectives and customer satisfaction | `onet-950-develop-pricing-strategies-balancing-firm` |
| Develop computer information resources, providing for data security and control, strategic computing | `onet-971-develop-computer-resources-providing-data` |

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
Example Intake: Analyze data gathered and develop solutions or alternative methods of proceeding
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-7277-analyze-data-gathered-develop-solutions","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Develop computer information resources, providing for data security and control, strategic computing
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-971-develop-computer-resources-providing-data","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Review and interpret government codes, and develop programs to ensure adherence to codes and facility safety
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-5228-review-interpret-government-codes-develop","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
