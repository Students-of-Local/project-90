---
name: gov-ins-premium-finance-pfa-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Annual premium, down-payment % & PFA APR to installment schedule & unearned pay | `gov-ins-premium-finance-pfa-calc` |
| Professional liability / medmal quotes to defense-inside/outside & consent audit | `gov-ins-prof-liab-hammer-audit` |
| Home/commercial property loss narrative to peril code, mitigation & reserve tier | `gov-ins-prop-fnol-peril-reserve` |
| WC paid comp/med + third-party tort recovery to statutory lien & future credit | `gov-ins-wc-third-party-subro` |
| Term life policy quotes (10/20/30-yr) to laddered-vs-single premium JSON | `life-insurance-ladder-calc` |
| Assemble and compile documents for loan closings | `onet-11293-assemble-compile-documents-loan-closings` |
| Write to field representatives, medical personnel, or others to obtain further information, quote rates | `onet-1262-write-field-medical-personnel-others` |
| Review company records to determine amount of insurance in force on single risk or group of closely related risks | `onet-1265-review-company-records-amount-insurance` |
| Verify adherence of documentation to customs, insurance, or regulatory requirements | `onet-17699-verify-adherence-documentation-customs-insurance` |
| Assess the potential impact of climate change on business financial issues | `onet-19573-assess-potential-impact-climate-change` |
| Examine documents to determine degree of risk from factors such as applicant health, financial standing and value | `onet-21045-examine-documents-degree-risk-factors` |
| Examine claims forms and other records to determine insurance coverage | `onet-21417-examine-claims-forms-records-insurance` |
| Analyze information gathered by investigation and report findings and recommendations | `onet-21418-analyze-gathered-investigation-report-findings` |
| Review police reports, medical treatment records, medical bills | `onet-21419-review-police-reports-medical-treatment` |
| Examine claims investigated by insurance adjusters | `onet-21427-examine-claims-investigated-insurance-adjusters` |
| Verify and analyze data used in settling claims | `onet-21428-verify-analyze-data-used-settling` |
| Enter claim payments, reserves and new claims on computer system | `onet-21429-enter-claim-payments-reserves-new` |
| Collect evidence to support contested claims in court | `onet-21431-collect-evidence-support-contested-claims` |
| Maintain claim files, such as records of settled claims and an inventory of claims requiring detailed analysis | `onet-21434-maintain-claim-files-records-settled` |
| Examine titles to property to determine validity and act as company agent in transactions with property owners | `onet-21438-examine-titles-property-validity-act` |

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
