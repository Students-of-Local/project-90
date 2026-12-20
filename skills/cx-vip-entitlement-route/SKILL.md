---
name: cx-vip-entitlement-route
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Incoming ticket org ID + CRM entitlement table to dedicated TAM & SLA fast-track | `cx-vip-entitlement-route` |
| Inbound security disclosure email to asset, CVSS vector & 24h ack SLA packet | `cx-vuln-report-intake-triage` |
| Draft agent reply + policy rules to pre-send QA scorecard JSON | `first-response-template-qa` |
| Help-center articles + current UI/CLI spec to stale-doc report | `kb-freshness-audit` |
| Support macro + ticket context to zero-placeholder reply draft | `macro-var-fill-check` |
| New-customer intake form to implementation queue & milestone JSON | `onboarding-ticket-route` |
| Review customer accounts to determine whether payments are made | `onet-11307-review-customer-accounts-whether-payments` |
| Review documents, such as production schedules, work orders, or staffing tables | `onet-11363-review-documents-production-schedules-orders` |
| Distribute production schedules or work orders to departments | `onet-11370-distribute-production-schedules-orders-department` |
| Compile information, such as production rates and progress, materials inventories, materials used | `onet-11371-compile-production-rates-progress-inventories` |
| Compile and prepare documentation related to production sequences, transportation, personnel schedules | `onet-11377-compile-prepare-documentation-production-sequence` |
| Read job orders to determine the type of work to be done, the quantities to be produced, and the materials needed | `onet-13288-read-job-orders-type-done` |
| Schedule tests or procedures for patients, such as lab work or x-rays, based on physician orders | `onet-20438-schedule-tests-patients-lab-rays` |
| Prepare, proofread, or process legal documents | `onet-21078-prepare-proofread-process-legal-documents` |
| Prepare and issue orders of the court | `onet-23275-prepare-issue-orders-court-probation` |
| Record case dispositions, court orders, or arrangements made for payment of court fees | `onet-23278-record-case-dispositions-court-orders` |
| Record information about financial status of customers and status of collection efforts | `onet-2474-record-about-financial-status-customers` |
| Perform various administrative functions for assigned accounts | `onet-2480-perform-various-administrative-functions-assigned` |
| Prepare purchase orders and send copies to suppliers and to departments originating requests | `onet-2531-prepare-purchase-orders-send-copies` |
| Review requisition orders to verify accuracy, terminology, and specifications | `onet-2536-review-requisition-orders-verify-accuracy` |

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
Example Intake: Compile and prepare documentation related to production sequences, transportation, personnel schedules
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-11377-compile-prepare-documentation-production-sequence","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Review requisition orders to verify accuracy, terminology, and specifications
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-2536-review-requisition-orders-verify-accuracy","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Incoming ticket org ID + CRM entitlement table to dedicated TAM & SLA fast-track
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"cx-vip-entitlement-route","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
