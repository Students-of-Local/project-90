---
name: onet-3780-examine-legal-data-advisability-defending
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Examine legal data to determine advisability of defending or prosecuting lawsuit | `onet-3780-examine-legal-data-advisability-defending` |
| Prepare legal briefs and opinions, and file appeals in state and federal courts of appeal | `onet-3785-prepare-legal-briefs-opinions-file` |
| Read documents on pleadings and motions to ascertain facts and issues | `onet-5647-read-documents-pleadings-motions-ascertain` |
| Review and evaluate data on documents | `onet-7618-review-evaluate-data-documents-claim` |
| Conduct hearings to review and decide claims regarding issues | `onet-7625-conduct-hearings-review-decide-claims` |
| Examine documentation such as mortgages, liens, judgments, easements, plat books, maps, contracts | `onet-9231-examine-documentation-mortgages-liens-judgments` |
| Read search requests to ascertain types of title evidence required and | `onet-9232-read-search-requests-ascertain-types` |
| Examine individual titles to determine if restrictions | `onet-9234-examine-individual-titles-restrictions-delinquent` |
| Prepare reports describing any title encumbrances encountered during searching activities and outlining actions | `onet-9235-prepare-reports-describing-any-title` |
| Verify accuracy and completeness of land-related documents accepted for registration | `onet-9236-verify-accuracy-completeness-land-documents` |
| Enter into record-keeping systems appropriate data needed to create new title records or to update existing ones | `onet-9238-enter-record-keeping-data-create` |
| Prepare and issue title commitments and title insurance policies, based on information compiled from title searches | `onet-9241-prepare-issue-title-commitments-title` |
| Prepare real estate closing statements, using knowledge and expertise in real estate procedures | `onet-9244-prepare-real-estate-closing-statements` |
| Determine whether land-related documents can be registered under the relevant legislation | `onet-9245-whether-land-documents-registered-under` |
| Assess fees related to registration of property-related documents | `onet-9246-assess-fees-registration-property-documents` |
| Old vs new policy text to structured change log | `policy-diff-summary` |
| Schema & forms to PII field inventory JSON | `privacy-data-inventory` |
| Old vs counter-party redline clause pairs to structured issue-list JSON | `redline-clause-summary` |
| Cloud SLA contract text to uptime-tier & credit-% lookup JSON | `sla-credit-clause-parse` |
| Audit folder filenames + Trust Services Criteria to evidence matrix | `soc2-evidence-index` |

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
