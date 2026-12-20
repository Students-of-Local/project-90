---
name: onet-17578-identify-report-safety-concerns-maintain
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Identify and report safety concerns to maintain a safe shopping and working environment | `onet-17578-identify-report-safety-concerns-maintain` |
| Maintain records of evidence and write and review reports | `onet-18708-maintain-records-evidence-write-review` |
| Identify, compare, classify, and file fingerprints | `onet-18710-identify-compare-classify-file-fingerprints` |
| Conduct personal background investigations | `onet-20758-conduct-personal-background-investigations-pre` |
| Develop and maintain log of surveillance observations | `onet-21145-develop-maintain-log-surveillance-observations` |
| Maintain records of prisoners' identification and charges | `onet-2117-maintain-records-prisoners-identification-charges` |
| Analyze intelligence data to identify patterns and trends in criminal activity | `onet-21199-analyze-intelligence-data-identify-patterns` |
| Schedule employee work assignments and set work priorities | `onet-22920-schedule-employee-assignments-set-priorities` |
| Maintain required maps and records | `onet-22923-maintain-required-maps-records` |
| Develop and document security procedures, policies, or standards | `onet-22944-develop-document-security-policies-standards` |
| Log items distributed to persons, such as keys and key cards | `onet-22948-log-distributed-persons-keys-key` |
| Schedule training or drills for emergencies, such as fires, bombs, and other threats | `onet-22955-schedule-training-drills-emergencies-fires` |
| Write and present department budgets to upper management or other stakeholders | `onet-22959-write-present-department-budgets-upper` |
| Record progress of investigation, maintain informational files on suspects | `onet-23024-record-progress-investigation-maintain-informatio` |
| Prepare reports that detail investigation findings | `onet-23029-prepare-reports-detail-investigation-findings` |
| Examine records and governmental agency files to find identifying data about suspects | `onet-23030-examine-records-governmental-agency-files` |
| Analyze completed police reports to determine what additional information and investigative work is needed | `onet-23033-analyze-completed-police-reports-what` |
| Examine records to locate links in chains of evidence or information | `onet-23050-examine-records-locate-links-chains` |
| Report all violations and suspicious behaviors to supervisors, verbally or in writing | `onet-4408-report-violations-suspicious-behaviors-verbally` |
| Maintain logs, prepare reports, and direct the preparation, handling, and maintenance of departmental records | `onet-569-maintain-logs-prepare-reports-direct` |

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
