---
name: cx-renewal-ryg-audit-check
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Renewal forecast RYG health tags vs telemetry & open-Sev1 rules to override QA | `cx-renewal-ryg-audit-check` |
| Rep remaining quarterly quota + open stage-qualified pipeline to 3x/4x coverage | `cx-rep-pipeline-coverage-calc` |
| New-hire AE start dates + 4-month ramp curve to monthly prorated quota table | `cx-rep-ramp-quota-prorate` |
| Channel reseller CPQ quote + partner tier % to MSRP discount & net-remit tie | `cx-reseller-tier-net-remit` |
| Sales RFP/security-questionnaire answer bank JSON to >180d unverified QA | `cx-rfp-answer-freshness-audit` |
| MQL timestamps vs first SDR call/email activity log to speed-to-lead SLA QA | `cx-speed-to-lead-sla-audit` |
| Quarterly closed-won deals + SPIFF campaign rules to verified SPIFF bonus list | `cx-spiff-eligibility-payout` |
| CRM opportunity stage-history log to skipped stages & missing exit-gate QA | `cx-stage-skip-exit-criteria` |
| Enterprise buyer vendor-onboarding checklist JSON to W9/SOC2/COI/ACH check | `cx-vendor-reg-packet-audit` |
| Sales call transcript to quote-grounded MEDDIC/BANT qualification card | `discovery-call-meddic` |
| Maintain customer records, using automated systems | `onet-11241-maintain-customer-records-automated` |
| Complete expense reports, sales reports, or other paperwork | `onet-11252-complete-expense-reports-sales-reports` |
| Compute customer's installation or production costs and estimate savings from new services, products, or equipment | `onet-11261-compute-customer-installation-production-costs` |
| Generate solar energy customer leads to develop new accounts | `onet-17654-generate-solar-energy-customer-leads` |
| Assess sites to determine suitability for solar equipment | `onet-17657-assess-sites-suitability-solar-equipment` |
| Develop marketing or strategic plans for sales territories | `onet-17660-develop-marketing-strategic-plans-sales` |
| Prepare or review detailed design drawings, specifications, or lists related to solar installations | `onet-17662-prepare-review-detailed-design-drawings` |
| Prepare sales contracts and order forms | `onet-20267-prepare-sales-contracts-order-forms` |
| Prepare and submit sales contracts for orders | `onet-20608-prepare-submit-sales-contracts-orders` |
| Identify prospective customers | `onet-20612-identify-prospective-customers-business-directori` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}
