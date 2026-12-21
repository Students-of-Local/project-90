---
name: onet-2034-schedule-appointments-patients
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Schedule appointments for patients | `onet-2034-schedule-appointments-patients` |
| Update or troubleshoot pharmacy information databases | `onet-20406-update-troubleshoot-pharmacy-databases` |
| Design evaluation programs regarding the quality and effectiveness of nursing practice or organizational systems | `onet-20416-design-evaluation-programs-regarding-quality` |
| Design patient education programs that include information required | `onet-20417-design-patient-education-programs-include` |
| Perform clerical tasks, such as filing, compiling and maintaining prescription records, or composing letters | `onet-2054-perform-clerical-tasks-filing-compiling` |
| Prepare, maintain, and record records of inventories, receipts, purchases, or deliveries | `onet-2057-prepare-maintain-record-records-inventories` |
| Develop, implement, and monitor quality control and quality assurance programs | `onet-20570-develop-implement-monitor-quality-control` |
| Archive case documentation and study materials as required by regulations and laws | `onet-20573-archive-case-documentation-study-required` |
| Process medical insurance claims, posting bill amounts and calculating copayments | `onet-2058-process-medical-insurance-claims-posting` |
| Collect and record patient information | `onet-22717-collect-record-patient-medical-history` |
| Compile and maintain records of preventive maintenance and instrument performance checks according | `onet-22778-compile-maintain-records-preventive-maintenance` |
| Calculate, or verify calculations of, prescribed radiation doses | `onet-22833-calculate-verify-calculations-prescribed-radiatio` |
| Design the arrangement of radiation fields to reduce exposure to critical patient structures | `onet-22837-design-arrangement-radiation-fields-reduce` |
| Record patient information, such as radiation doses administered, in patient records | `onet-22849-record-patient-radiation-doses-administered` |
| Compile and maintain patients' medical records to document condition and treatment and to provide data | `onet-22878-compile-maintain-patients-medical-records` |
| Identify, compile, abstract, and code patient data, using standard classification systems | `onet-22881-identify-compile-abstract-code-patient` |
| Maintain or operate a variety of health record indexes or storage and retrieval systems to collect, classify | `onet-22882-maintain-operate-variety-health-record` |
| Process patient admission or discharge documents | `onet-22885-process-patient-admission-discharge-documents` |
| Review records for completeness, accuracy, and compliance with regulations | `onet-22890-review-records-completeness-accuracy-compliance` |
| Scan patients' health records into electronic formats | `onet-22891-scan-patients-health-records-electronic` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}
