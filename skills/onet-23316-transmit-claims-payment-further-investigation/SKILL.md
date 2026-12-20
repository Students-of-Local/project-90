---
name: onet-23316-transmit-claims-payment-further-investigation
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Transmit claims for payment or further investigation | `onet-23316-transmit-claims-payment-further-investigation` |
| Review insurance policy to determine coverage | `onet-23318-review-insurance-policy-coverage` |
| Process and record new insurance policies and claims | `onet-23319-process-record-new-insurance-policies` |
| Organize or work with detailed office or warehouse records | `onet-23320-organize-detailed-office-warehouse-records` |
| Correspond with insured or agent to obtain information or to inform them of account status or changes | `onet-23322-correspond-insured-agent-obtain-inform` |
| Review and verify data, such as age, name, address, and principal sum and value of property | `onet-23323-review-verify-data-age-name` |
| Examine letters from policyholders or agents, original insurance applications | `onet-23325-examine-letters-policyholders-agents-original` |
| Transcribe data to worksheets, and enter data into computer for use in preparing documents and adjusting accounts | `onet-23326-transcribe-data-worksheets-enter-data` |
| Notify insurance agent and accounting department of policy cancellation | `onet-23327-notify-insurance-agent-accounting-department` |
| Process, prepare, and submit business or government forms | `onet-23329-process-prepare-submit-business-government` |
| Collect initial premiums and issue receipts | `onet-23330-collect-initial-premiums-issue-receipts` |
| Calculate premiums, refunds, commissions, adjustments, or new reserve requirements, using insurance rate standards | `onet-23336-calculate-premiums-refunds-commissions-adjustment` |
| Enter insurance- and claims-related information into database systems | `onet-23337-enter-insurance-claims-database` |
| Organize or work with detailed office or warehouse records, maintaining files for each policyholder | `onet-23339-organize-detailed-office-warehouse-records` |
| Review insurance policy terms to determine whether a particular loss is covered by insurance | `onet-2587-review-insurance-policy-terms-whether` |
| Develop, implement, administer, and evaluate personnel and labor relations programs | `onet-3361-develop-implement-administer-evaluate-personnel` |
| Calculate premiums and establish payment method | `onet-719-calculate-premiums-establish-payment-method` |
| Estimate parts and labor to repair damage | `onet-7246-estimate-parts-labor-repair-damage` |
| Review repair cost estimates with automobile repair shop to secure agreement on cost of repairs | `onet-7247-review-repair-cost-estimates-automobile` |
| Evaluate practicality of repair as opposed to payment of market value of vehicle before accident | `onet-7249-evaluate-practicality-repair-opposed-payment` |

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
