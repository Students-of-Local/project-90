---
name: onet-12882-review-orders-product-types-quantities
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Review orders to determine product types and quantities required to meet demand | `onet-12882-review-orders-product-types-quantities` |
| Maintain records of business transactions and product inventories | `onet-12883-maintain-records-business-transactions-product` |
| Examine or test crops or products to estimate their value, determine their grade | `onet-12884-examine-test-crops-products-estimate` |
| Estimate land production possibilities, surveying property and studying factors such as crop rotation history | `onet-12888-estimate-land-production-possibilities-surveying` |
| Write proposals, project reports, informational brochures, or other documents on wastewater purification | `onet-15621-write-proposals-project-reports-informational` |
| Document physical supply chain processes | `onet-15691-document-physical-supply-chain-workflows` |
| Analyze inventories to determine how to increase inventory turns, reduce waste, or optimize customer service | `onet-15696-analyze-inventories-how-increase-inventory` |
| Analyze information about supplier performance or procurement program success | `onet-15697-analyze-about-supplier-performance-procurement` |
| Develop procedures for coordination of supply chain management with other functional areas | `onet-15700-develop-coordination-supply-chain-management` |
| Maintain inventory of shipping supplies | `onet-15705-maintain-inventory-shipping-supplies-boxes` |
| Develop or revise business plans for online business, emphasizing factors such as product line, pricing | `onet-15725-develop-revise-business-plans-online` |
| Perform or direct inventory investigations in response to shrink results outside of acceptable ranges | `onet-15794-perform-direct-inventory-investigations-response` |
| Monitor compliance to operational, safety, or inventory control procedures, including physical security standards | `onet-15805-monitor-compliance-operational-safety-inventory` |
| Develop specifications for equipment, tools, facility layouts, or material-handling systems | `onet-15866-develop-specifications-equipment-tools-facility` |
| Review contractual commitments, customer specifications | `onet-15867-review-contractual-commitments-customer-specifica` |
| Prepare or validate documentation | `onet-15868-prepare-validate-documentation-automated-logistic` |
| Analyze or interpret logistics data involving customer service, forecasting, procurement, manufacturing | `onet-15876-analyze-interpret-logistics-data-involving` |
| Identify opportunities for inventory reductions | `onet-15881-identify-opportunities-inventory-reductions` |
| Enter logistics-related data into databases | `onet-15883-enter-logistics-data-databases` |
| Develop or maintain payment systems to ensure accuracy of vendor payments | `onet-15884-develop-maintain-payment-accuracy-vendor` |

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
