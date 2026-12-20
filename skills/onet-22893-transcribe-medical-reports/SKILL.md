---
name: onet-22893-transcribe-medical-reports
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Transcribe medical reports | `onet-22893-transcribe-medical-reports` |
| Record and evaluate patient and family health and food history | `onet-23915-record-evaluate-patient-family-health` |
| Enter prescription information into computer databases | `onet-23924-enter-prescription-computer-databases` |
| Develop policies for food service or nutritional programs to assist in health promotion and disease control | `onet-320-develop-policies-food-service-nutritional` |
| Develop curriculum and prepare manuals, visual aids, course outlines, and other materials used in teaching | `onet-322-develop-curriculum-prepare-manuals-visual` |
| Write research reports and other publications to document and communicate research findings | `onet-333-write-research-reports-publications-document` |
| Prepare and submit reports and charts to treatment team | `onet-396-prepare-submit-reports-charts-treatment` |
| Calculate, measure, and record radiation dosage or radiopharmaceuticals received, used, and disposed | `onet-4148-calculate-measure-record-radiation-dosage` |
| Record and process results of procedures | `onet-4155-record-process-results` |
| Develop treatment procedures for nuclear medicine treatment programs | `onet-4163-develop-treatment-nuclear-medicine-treatment` |
| Prepare work orders and instructions for grinding lenses and fabricating eyeglasses | `onet-4203-prepare-orders-instructions-grinding-lenses` |
| Maintain records of customer prescriptions, work orders, and payments | `onet-4205-maintain-records-customer-prescriptions-orders` |
| Perform administrative duties | `onet-4206-perform-administrative-duties-tracking-inventory` |
| Record food and fluid intake and output | `onet-515-record-food-fluid-intake-output` |
| Record treatment information in patient records | `onet-552-record-treatment-patient-records` |
| Schedule appointments, prepare bills and receive payment for dental services, complete insurance forms | `onet-563-schedule-appointments-prepare-bills-receive` |
| Monitor patients' physical and emotional well-being and report unusual behavior or physical ailments | `onet-6944-monitor-patients-physical-emotional-well` |
| Issue medications from dispensary and maintain records in accordance with specified procedures | `onet-6954-issue-medications-dispensary-maintain-records` |
| Collect, record, and maintain patient information, such as medical history, reports, or examination results | `onet-7774-collect-record-maintain-patient-medical` |
| Prepare government and organizational reports on birth, death, and disease statistics, workforce evaluations | `onet-7817-prepare-government-organizational-reports-birth` |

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
Example Intake: Prepare work orders and instructions for grinding lenses and fabricating eyeglasses
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-4203-prepare-orders-instructions-grinding-lenses","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Prepare government and organizational reports on birth, death, and disease statistics, workforce evaluations
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-7817-prepare-government-organizational-reports-birth","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Transcribe medical reports
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-22893-transcribe-medical-reports","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
