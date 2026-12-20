---
name: onet-5303-examine-analyze-tax-assets-liabilities
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Shearing clip bale weights + core-test yield % & micron class to clean lot $ | `mfg-wool-clip-micron-clean-yield` |
| Spray application timestamps + EPA REI/PHI hours to field re-entry & harvest | `mfg-wps-rei-phi-harvest-gate` |
| Write reports of findings and recommendations and advise farmers, growers | `onet-14851-write-reports-findings-recommendations-advise` |
| Examine and analyze tax assets and liabilities to determine resolution of delinquent tax problems | `onet-5303-examine-analyze-tax-assets-liabilities` |
| Determine appropriate methods of debt settlement | `onet-5305-methods-debt-settlement-offers-compromise` |
| Prepare briefs and assist in searching and seizing records to prepare charges and documentation for court cases | `onet-5307-prepare-briefs-assist-searching-seizing` |
| Review balance sheets, operating income and expense accounts | `onet-7320-review-balance-sheets-operating-income` |
| Review audit reports of internal and external auditors to monitor adequacy of scope of reports or | `onet-7321-review-audit-reports-internal-external` |
| Compute taxes owed or overpaid | `onet-7358-compute-taxes-owed-overpaid-adding` |
| Prepare or assist in preparing simple to complex tax returns for individuals or small businesses | `onet-7359-prepare-assist-preparing-simple-complex` |
| Review financial records, such as income statements and documentation of expenditures to determine forms needed | `onet-7362-review-financial-records-income-statements` |
| Calculate form preparation fees according to return complexity and processing time required | `onet-7365-calculate-form-preparation-fees-according` |
| Check data input or verify totals on forms prepared by others to detect errors in arithmetic, data entry | `onet-7366-check-data-input-verify-totals` |
| Perform administrative support tasks | `onet-746-perform-administrative-support-tasks-proofreading` |
| Perform bookkeeping duties | `onet-787-perform-bookkeeping-duties-credits-collections` |
| Complete and mail bills, contracts, policies, invoices, or checks | `onet-829-complete-mail-bills-contracts-policies` |
| Review records or reports pertaining to activities such as production, payroll, or shipping to verify details | `onet-9710-review-records-reports-pertaining-production` |
| Prepare customer invoices and accept payment | `onet-9751-prepare-customer-invoices-accept-payment` |
| Check source data to verify completeness and accuracy | `onet-9792-check-source-data-verify-completeness` |
| Check survey responses for errors | `onet-9799-check-survey-responses-errors-use` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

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
