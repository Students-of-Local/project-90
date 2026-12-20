---
name: onet-17265-record-athletes-medical-histories-perform
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Record athletes' medical histories, and perform physical examinations | `onet-17265-record-athletes-medical-histories-perform` |
| Record athletes' medical care information, and maintain medical records | `onet-17268-record-athletes-medical-care-maintain` |
| Develop, implement, or evaluate programs such as outreach activities, community mental health programs | `onet-17317-develop-implement-evaluate-programs-outreach` |
| Develop and implement training programs for trainees, medical students | `onet-17374-develop-implement-training-programs-trainees` |
| Summarize test results and report to appropriate authorities | `onet-17376-summarize-test-results-report-authorities` |
| Determine optimal time sequences and methods for manual or robotic cell harvests | `onet-17384-optimal-time-sequences-methods-manual` |
| Assess patients' psychological or emotional needs | `onet-17503-assess-patients-psychological-emotional-needs` |
| Write detailed consultation reports to provide information on complex genetic concepts | `onet-17511-write-detailed-consultation-reports-provide` |
| Collect for, or share with, research projects patient data on specific genetic disorders or syndromes | `onet-17513-collect-share-research-projects-patient` |
| Evaluate or make recommendations for standards of care or clinical operations | `onet-17515-evaluate-make-recommendations-standards-care` |
| Identify funding sources and write grant proposals for eligible programs or services | `onet-17516-identify-funding-sources-write-grant` |
| Collect and report data on topics | `onet-17673-collect-report-data-topics-patient` |
| Prepare reports to document patients' care activities | `onet-18020-prepare-reports-document-patients-care` |
| Analyze prescribing trends to monitor patient compliance and to prevent excessive usage or harmful interactions | `onet-1810-analyze-prescribing-trends-monitor-patient` |
| Maintain records, such as pharmacy files, patient profiles, charge system files, inventories | `onet-1812-maintain-records-pharmacy-files-patient` |
| Prepare and submit case reports or summaries to government or mental health agencies | `onet-1837-prepare-submit-case-reports-summaries` |
| Schedule follow-up visits to monitor patients or evaluate health or illness care | `onet-18379-schedule-follow-visits-monitor-patients` |
| Maintain complete and detailed records of patients' health care plans and prognoses | `onet-18399-maintain-complete-detailed-records-patients` |
| Maintain professional development through activities such as postgraduate education, continuing education | `onet-18406-maintain-professional-development-postgraduate-ed` |
| Document patients' histories | `onet-18418-document-patients-histories-identifying-data` |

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
Example Intake: Identify funding sources and write grant proposals for eligible programs or services
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-17516-identify-funding-sources-write-grant","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Document patients' histories
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-18418-document-patients-histories-identifying-data","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Record athletes' medical histories, and perform physical examinations
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-17265-record-athletes-medical-histories-perform","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
