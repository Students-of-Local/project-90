---
name: mfg-lcl-wm-revenue-ton-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| LCL ocean cargo dims & kg to Weight/Measure (W/M) revenue-ton invoice check | `mfg-lcl-wm-revenue-ton-audit` |
| Multi-pallet LTL tender dimensions to linear-foot & cubic-capacity fee audit | `mfg-ltl-linear-foot-rule-check` |
| Pallet dims/weights + carrier reweigh bill to PCF density & NMFC class audit | `mfg-ltl-nmfc-pcf-density-audit` |
| In-house tooling/variable costs vs supplier quotes to breakeven volume table | `mfg-make-vs-buy-crossover-calc` |
| Master BOL and House BOL manifests to piece-count and weight tie-out | `mfg-mbl-hbl-consolidation-tie` |
| Supplier pickup windows + LTL quotes to consolidated milk-run vs LTL cost | `mfg-milkrun-inbound-route-plan` |
| Container discharge, gate-out & empty-return dates to demurrage/per-diem calc | `mfg-ocean-demurrage-detention` |
| Warehouse storage log + sanitation tickets to organic/allergen segregation QA | `mfg-organic-allergen-aisle-qa` |
| Multi-leg shipment weights/modes/distances to GLEC Scope 3 tCO2e inventory | `mfg-scope3-cat4-freight-co2e` |
| Safety Data Sheet text to 16-section GHS H/P-code & Section 14 UN audit | `mfg-sds-16section-ghs-audit` |
| Ocean shipping instructions to Sea Waybill vs Original BOL release audit | `mfg-sea-waybill-negotiability-qa` |
| Import HTS lines + origin countries to Section 301/232 stacked tariff JSON | `mfg-sec301-232-duty-stack` |
| Maintain records of goods ordered and received | `onet-1020-maintain-records-goods-ordered-received` |
| Prepare and process requisitions and purchase orders for supplies and equipment | `onet-1022-prepare-process-requisitions-purchase-orders` |
| Review purchase order claims and contracts for conformance to company policy | `onet-1025-review-purchase-order-claims-contracts` |
| Develop and implement purchasing and contract management instructions, policies, and procedures | `onet-1027-develop-implement-purchasing-contract-management` |
| Review, evaluate, and approve specifications for issuing and awarding bids | `onet-1031-review-evaluate-approve-specifications-issuing` |
| Prepare bid awards requiring board approval | `onet-1033-prepare-bid-awards-requiring-board` |
| Check passenger and cargo distributions and fuel amounts to ensure that weight and balance specifications are met | `onet-10570-check-passenger-cargo-distributions-fuel` |
| Record in log books information, such as flight times, distances flown, and fuel consumption | `onet-10578-record-log-books-flight-times` |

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
