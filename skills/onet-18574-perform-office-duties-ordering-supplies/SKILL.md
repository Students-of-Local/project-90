---
name: onet-18574-perform-office-duties-ordering-supplies
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Perform general office duties | `onet-18574-perform-office-duties-ordering-supplies` |
| Process payroll information | `onet-18578-process-payroll` |
| Prepare and distribute invoices to bill clients or pay account expenses | `onet-18780-prepare-distribute-invoices-bill-clients` |
| Maintain or update records of client account activity | `onet-18940-maintain-update-records-client-account` |
| Conduct environmental audits for logistics activities, such as storage, distribution, or transportation | `onet-20002-conduct-environmental-audits-logistics-storage` |
| Create models or scenarios to predict the impact of changing circumstances | `onet-20003-create-models-scenarios-predict-impact` |
| Enter carbon-output or environmental-impact data into spreadsheets or environmental management or auditing | `onet-20014-enter-carbon-output-environmental-impact` |
| Review clients' accounts and plans regularly to determine whether life changes, economic changes | `onet-20183-review-clients-accounts-plans-regularly` |
| Perform payroll functions, such as maintaining timekeeping information and processing and submitting payroll | `onet-20285-perform-payroll-functions-maintaining-timekeeping` |
| Collect and deposit money into accounts, disburse funds from cash accounts to pay bills or invoices | `onet-20286-collect-deposit-money-accounts-disburse` |
| Perform office duties, such as telemarketing or customer service inquiries, maintaining staff records | `onet-20435-perform-office-duties-telemarketing-customer` |
| Document security transactions | `onet-20622-document-security-transactions-purchases-sales` |
| Complete general financial activities | `onet-20631-complete-financial-processing-accounts-payable` |
| Balance cash and payroll accounts | `onet-20901-balance-cash-payroll-accounts` |
| Schedule appointments with clients | `onet-21165-schedule-appointments-clients` |
| Conduct security audits to identify potential vulnerabilities related to physical security or staff safety | `onet-21484-conduct-security-audits-identify-potential` |
| Prepare detailed reports on audit findings | `onet-21505-prepare-detailed-reports-audit-findings` |
| Report to management about asset utilization and audit results | `onet-21506-report-management-about-asset-utilization` |
| Collect and analyze data to detect deficient controls, duplicated effort, extravagance, fraud | `onet-21507-collect-analyze-data-detect-deficient` |
| Examine and evaluate financial and information systems | `onet-21511-examine-evaluate-financial-recommending-controls` |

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
