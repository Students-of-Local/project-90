---
name: onet-2443-prepare-documents-representation-contracts-purchas
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare documents such as representation contracts, purchase agreements, closing statements, deeds, and leases | `onet-2443-prepare-documents-representation-contracts-purchas` |
| Compare a property with similar properties that have recently sold to determine its competitive market price | `onet-2447-compare-property-similar-properties-recently` |
| Generate lists of properties that are compatible with buyers' needs and financial resources | `onet-2449-generate-lists-properties-compatible-buyers` |
| Evaluate mortgage options to help clients obtain financing at the best prevailing rates and terms | `onet-2459-evaluate-mortgage-options-help-clients` |
| Monitor fulfillment of purchase contract terms to ensure that they are handled in a timely manner | `onet-4601-monitor-fulfillment-purchase-contract-terms` |
| Maintain knowledge of real estate law, local economies, fair housing laws, types of available mortgages | `onet-4605-maintain-knowledge-real-estate-law` |
| Check work completed by loan officers, attorneys, or other professionals to ensure that it is performed properly | `onet-4606-check-completed-loan-attorneys-professionals` |
| Maintain awareness of current income tax regulations, local zoning, building and tax laws | `onet-4609-maintain-awareness-current-income-tax` |
| Determine and certify the eligibility of prospective tenants, following government regulations | `onet-7227-certify-eligibility-prospective-tenants-following` |
| Prepare and administer contracts for provision of property services | `onet-7234-prepare-administer-contracts-provision-property` |
| Analyze information on property values, taxes, zoning, population growth | `onet-7245-analyze-property-values-taxes-zoning` |
| Estimate or quote prices, credit or contract terms, warranties, and delivery dates | `onet-8116-estimate-quote-prices-credit-contract` |
| Prepare drawings, estimates, and bids that meet specific customer needs | `onet-8118-prepare-drawings-estimates-bids-meet` |
| Monitor market conditions, product innovations, and competitors' products, prices, and sales | `onet-8122-monitor-market-conditions-product-innovations` |
| Monitor sales staff performance to ensure that goals are met | `onet-9661-monitor-sales-staff-performance-goals` |
| Analyze details of sales territories to assess their growth potential and to set quotas | `onet-9671-analyze-details-sales-territories-assess` |
| Prepare rental or lease agreements, specifying charges and payment procedures for use of machinery, tools | `onet-9675-prepare-rental-lease-agreements-specifying` |
| Create sales or service contracts for products or services | `onet-9690-create-sales-service-contracts-products` |
| Write technical documentation for products | `onet-9695-write-technical-documentation-products` |
| Rental purchase price, land/building split & placed-in-service date to 27.5-yr table | `property-depreciation-27yr` |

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
Example Intake: Analyze information on property values, taxes, zoning, population growth
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-7245-analyze-property-values-taxes-zoning","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Rental purchase price, land/building split & placed-in-service date to 27.5-yr table
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"property-depreciation-27yr","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Prepare documents such as representation contracts, purchase agreements, closing statements, deeds, and leases
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-2443-prepare-documents-representation-contracts-purchas","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
