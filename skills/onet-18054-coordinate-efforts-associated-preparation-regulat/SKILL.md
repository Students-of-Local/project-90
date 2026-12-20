---
name: onet-18054-coordinate-efforts-associated-preparation-regulat
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Coordinate efforts associated with the preparation of regulatory documents or submissions | `onet-18054-coordinate-efforts-associated-preparation-regulat` |
| Determine the types of regulatory submissions or internal documentation that are required | `onet-18055-types-regulatory-submissions-internal-documentati` |
| Maintain current knowledge base of existing and emerging regulations, standards, or guidance documents | `onet-18058-maintain-current-knowledge-base-existing` |
| Prepare or maintain technical files as necessary to obtain and sustain product approval | `onet-18062-prepare-maintain-technical-files-obtain` |
| Review clinical protocols to ensure collection of data needed for regulatory submissions | `onet-18065-review-clinical-protocols-collection-data` |
| Research hardware or software products to meet technical networking or security needs | `onet-19011-research-hardware-software-products-meet` |
| Conduct environmental audits to ensure adherence to environmental standards | `onet-19534-conduct-environmental-audits-adherence-environmen` |
| Evaluate testing procedures to meet the specifications of environmental monitoring programs | `onet-19537-evaluate-testing-meet-specifications-environmenta` |
| Determine requirements applying to treatment, storage, shipment | `onet-19553-requirements-applying-treatment-storage-shipment` |
| Prepare data to calculate sewer service charges and capacity fees | `onet-20473-prepare-data-calculate-sewer-service` |
| Develop risk management strategies based on assessment of product, compliance, or operational risks | `onet-21092-develop-risk-management-strategies-assessment` |
| Identify relevant guidance documents, international standards, or consensus standards | `onet-21094-identify-relevant-guidance-documents-internationa` |
| Read through contracts, regulations, and procedural guidelines to ensure comprehension and compliance | `onet-21269-read-contracts-regulations-procedural-guidelines` |
| Monitor security policies, programs or procedures to ensure compliance with internal security policies | `onet-21300-monitor-security-policies-programs-compliance` |
| Maintain records to demonstrate compliance with safety and environmental laws, regulations, or policies | `onet-21335-maintain-records-demonstrate-compliance-safety` |
| Develop or implement software tools to assist in the detection, prevention, and analysis of security threats | `onet-21772-develop-implement-software-tools-assist` |
| Develop or install software, such as firewalls and data encryption programs, to protect sensitive information | `onet-21773-develop-install-software-firewalls-data` |
| Review security assessments for computing environments or check for compliance | `onet-21781-review-security-assessments-computing-environment` |
| Write reports regarding investigations of information security breaches or network evaluations | `onet-21785-write-reports-regarding-investigations-security` |
| Analyze log files or other digital information to identify the perpetrators of network intrusions | `onet-21787-analyze-log-files-digital-identify` |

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
Example Intake: Develop risk management strategies based on assessment of product, compliance, or operational risks
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-21092-develop-risk-management-strategies-assessment","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Analyze log files or other digital information to identify the perpetrators of network intrusions
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-21787-analyze-log-files-digital-identify","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Coordinate efforts associated with the preparation of regulatory documents or submissions
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-18054-coordinate-efforts-associated-preparation-regulat","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
