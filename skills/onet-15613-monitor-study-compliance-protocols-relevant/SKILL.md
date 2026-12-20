---
name: onet-15613-monitor-study-compliance-protocols-relevant
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Monitor study activities to ensure compliance with protocols and with all relevant local, federal | `onet-15613-monitor-study-compliance-protocols-relevant` |
| Maintain required records of study activity including case report forms, drug dispensation records | `onet-15614-maintain-required-records-study-activity` |
| Verify that software technology is in place to adequately provide oversight and monitoring in all required areas | `onet-15636-verify-software-technology-place-adequately` |
| Maintain documentation of compliance activities, such as complaints received or investigation outcomes | `onet-15638-maintain-documentation-compliance-complaints-rece` |
| Review communications such as securities sales advertising | `onet-15643-review-communications-securities-sales-advertisin` |
| Report violations of compliance or regulatory standards | `onet-15645-report-violations-compliance-regulatory-standards` |
| Prepare management reports regarding compliance operations and progress | `onet-15647-prepare-management-reports-regarding-compliance` |
| Monitor compliance systems to ensure their effectiveness | `onet-15649-monitor-compliance-effectiveness` |
| Identify compliance issues that require follow-up or investigation | `onet-15650-identify-compliance-issues-require-follow` |
| Design or implement improvements in communication, monitoring, or enforcement of compliance standards | `onet-15654-design-implement-improvements-communication-monit` |
| Conduct periodic internal reviews or audits to ensure that compliance procedures are followed | `onet-15655-conduct-periodic-internal-reviews-audits` |
| Verify regulatory compliance of transaction reporting | `onet-15661-verify-regulatory-compliance-transaction-reportin` |
| Review offering documents or marketing materials to ensure regulatory compliance | `onet-15666-review-offering-documents-marketing-regulatory` |
| Monitor regulatory or tax law changes to ensure fund compliance or to capitalize on development opportunities | `onet-15670-monitor-regulatory-tax-law-changes` |
| Review civil design, engineering | `onet-15831-review-civil-design-engineering-construction` |
| Interpret government regulations and applicable codes to ensure compliance | `onet-15949-interpret-government-regulations-applicable-codes` |
| Implement controls to provide security for operating systems, software, and data | `onet-16075-implement-controls-provide-security-operating` |
| Design databases to support business applications, ensuring system scalability, security, performance | `onet-16109-design-databases-support-business-applications` |
| Identify and classify documents or other electronic content according to characteristics such as security level | `onet-16239-identify-classify-documents-electronic-content` |
| Monitor operations to ensure compliance with applicable health, safety, or hygiene standards | `onet-17609-monitor-operations-compliance-applicable-health` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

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

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
