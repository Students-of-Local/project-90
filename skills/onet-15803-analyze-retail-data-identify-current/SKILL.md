---
name: onet-15803-analyze-retail-data-identify-current
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Analyze retail data to identify current or emerging trends in theft or fraud | `onet-15803-analyze-retail-data-identify-current` |
| Identify potential for loss and develop strategies to eliminate it | `onet-15806-identify-potential-loss-develop-strategies` |
| Review or evaluate proposals or bids to make recommendations regarding awarding of contracts | `onet-15829-review-evaluate-proposals-bids-make` |
| Prepare wind project documentation, including diagrams or layouts | `onet-15833-prepare-wind-project-documentation-diagrams` |
| Prepare or assist in the preparation of applications for environmental, building, or other required permits | `onet-15837-prepare-assist-preparation-applications-environme` |
| Prepare and submit permit applications for demolition, cleanup, remediation, or construction projects | `onet-15845-prepare-submit-permit-applications-demolition` |
| Maintain records of decisions, actions, and progress related to environmental redevelopment projects | `onet-15846-maintain-records-decisions-actions-progress` |
| Develop or implement plans for the sustainable regeneration of brownfield sites | `onet-15860-develop-implement-plans-sustainable-regeneration` |
| Classify goods according to tariff coding system | `onet-15941-classify-goods-according-tariff-coding` |
| Calculate duty and tariff payments owed on shipments | `onet-15942-calculate-duty-tariff-payments-owed` |
| Identify methods for interfacing Web application technologies | `onet-16176-identify-methods-interfacing-web-application` |
| Prepare electronic commerce designs or prototypes | `onet-16181-prepare-electronic-commerce-designs-prototypes` |
| Identify and develop commercial or technical specifications | `onet-16183-identify-develop-commercial-technical-specificati` |
| Develop transactional Web applications, using Web programming software and knowledge of programming languages | `onet-16184-develop-transactional-web-applications-web` |
| Assess marketing potential of new and existing store locations, considering statistics and expenditures | `onet-17-assess-marketing-potential-new-existing` |
| Develop or implement environmental protection programs | `onet-19520-develop-implement-environmental-protection-progra` |
| Develop or implement programs | `onet-19525-develop-implement-programs-improve-sustainability` |
| Monitor customer preferences to determine focus of sales efforts | `onet-2-monitor-customer-preferences-focus-sales` |
| Develop and coordinate educational programs for residents | `onet-20137-develop-coordinate-educational-programs-residents` |
| Identify appropriate Key Performance Indicators (KPIs) and report key metrics from digital campaigns | `onet-20326-identify-key-performance-indicators-kpis` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields -- if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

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

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
