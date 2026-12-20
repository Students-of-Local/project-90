---
name: onet-10848-review-evaluate-applications-registration-product
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Review and evaluate applications for registration of products containing dangerous materials | `onet-10848-review-evaluate-applications-registration-product` |
| Monitor event activities to ensure compliance with applicable regulations and laws, satisfaction of participants | `onet-1210-monitor-event-compliance-applicable-regulations` |
| Develop standards and guidelines for the use and acquisition of software and to protect vulnerable information | `onet-1298-develop-standards-guidelines-use-acquisition` |
| Review statistical studies, technological advances | `onet-15407-review-statistical-studies-technological-advances` |
| Review quality documentation necessary for regulatory submissions and inspections | `onet-15414-review-quality-documentation-regulatory-submissio` |
| Prepare environmental permit applications or compliance reports | `onet-15437-prepare-environmental-permit-applications-complia` |
| Review biomass operations performance specifications to ensure compliance with regulatory requirements | `onet-15471-review-biomass-operations-performance-specificati` |
| Check hydroelectric operations for compliance with prescribed operating limits | `onet-15518-check-hydroelectric-operations-compliance-prescri` |
| Review all regulatory agency submission materials to ensure timeliness, accuracy, comprehensiveness | `onet-18037-review-regulatory-agency-submission-timeliness` |
| Review materials such as marketing literature or user manuals to ensure that regulatory agency requirements are met | `onet-18038-review-marketing-literature-user-manuals` |
| Establish procedures or systems for publishing document submissions in hardcopy or electronic formats | `onet-18043-establish-publishing-document-submissions-hardcop` |
| Review product promotional materials, labeling, batch records, specification sheets | `onet-18051-review-product-promotional-labeling-batch` |
| Compile and maintain regulatory documentation databases or systems | `onet-18053-compile-maintain-regulatory-documentation-databas` |
| Develop or track quality metrics | `onet-18068-develop-track-quality-metrics` |
| Review adverse drug reactions and file all related reports in accordance with regulatory agency guidelines | `onet-18070-review-adverse-drug-reactions-file` |
| Review employer practices or employee data to ensure compliance with contracts on matters such as wages, hours | `onet-18893-review-employer-practices-employee-data` |
| Develop or recommend network security measures | `onet-18971-develop-recommend-network-security-measures` |
| Analyze and report computer network security breaches or attempted breaches | `onet-19003-analyze-report-computer-network-security` |
| Monitor product import or export processes to ensure compliance with regulatory or legal requirements | `onet-21353-monitor-product-import-export-compliance` |
| Evaluate applications, records, or documents to gather information about eligibility or liability issues | `onet-21447-evaluate-applications-records-documents-gather` |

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
Example Intake: Establish procedures or systems for publishing document submissions in hardcopy or electronic formats
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-18043-establish-publishing-document-submissions-hardcop","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Evaluate applications, records, or documents to gather information about eligibility or liability issues
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-21447-evaluate-applications-records-documents-gather","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Review and evaluate applications for registration of products containing dangerous materials
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-10848-review-evaluate-applications-registration-product","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
