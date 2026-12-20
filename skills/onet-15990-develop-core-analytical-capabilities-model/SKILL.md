---
name: onet-15990-develop-core-analytical-capabilities-model
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Develop core analytical capabilities or model libraries | `onet-15990-develop-core-analytical-capabilities-model` |
| Apply mathematical or statistical techniques to address practical issues in finance | `onet-15997-apply-mathematical-statistical-techniques-address` |
| Review reports of suspected fraud to determine need for further investigation | `onet-16045-review-reports-suspected-fraud-need` |
| Prepare written reports of investigation findings | `onet-16046-prepare-written-reports-investigation-findings` |
| Document all investigative activities | `onet-16053-document-investigative` |
| Create and maintain logs, records, or databases of information about fraudulent activity | `onet-16054-create-maintain-logs-records-databases` |
| Conduct in-depth investigations of suspicious financial activity, such as suspected money-laundering efforts | `onet-16056-conduct-depth-investigations-suspicious-financial` |
| Conduct financial modeling for online marketing programs or Web site revenue forecasting | `onet-16187-conduct-financial-modeling-online-marketing` |
| Collect and analyze Web metrics | `onet-16192-collect-analyze-web-metrics-visits` |
| Perform accounting duties | `onet-17610-perform-accounting-duties-recording-daily` |
| Establish regulatory priorities or budgets and allocate resources and workloads | `onet-18027-establish-regulatory-priorities-budgets-allocate` |
| Monitor budgets, expense reports, or other financial data for fundraising organizations | `onet-18918-monitor-budgets-expense-reports-financial` |
| Conduct research to identify the goals, net worth, charitable donation history | `onet-18926-conduct-research-identify-goals-net` |
| Assess clients' overall financial situations by reviewing income, assets, debts, expenses, credit reports | `onet-18934-assess-clients-overall-financial-situations` |
| Create debt management plans, spending plans, or budgets to assist clients to meet financial goals | `onet-18936-create-debt-management-plans-spending` |
| Estimate time for debt repayment, given amount of debt, interest rates, and available funds | `onet-18937-estimate-time-debt-repayment-given` |
| Prepare written documents to establish contracts with or communicate financial recommendations to clients | `onet-18942-prepare-written-documents-establish-contracts` |
| Review changes to financial, family | `onet-18947-review-changes-financial-family-employment` |
| Create action plans to assist clients in obtaining permanent housing via rent or mortgage programs | `onet-18950-create-action-plans-assist-clients` |
| Evaluate modes of training delivery | `onet-19559-evaluate-modes-training-delivery-person` |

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
