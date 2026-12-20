---
name: onet-15886-develop-maintain-freight-rate-databases
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Develop or maintain freight rate databases for use by supply chain departments | `onet-15886-develop-maintain-freight-rate-databases` |
| Prepare reports on logistics performance measures | `onet-15895-prepare-reports-logistics-performance-measures` |
| Monitor inventory transactions at warehouse facilities to assess receiving, storage, shipping | `onet-15897-monitor-inventory-transactions-warehouse-faciliti` |
| Maintain databases of logistics information | `onet-15898-maintain-databases-logistics` |
| Maintain logistics records in accordance with corporate policies | `onet-15899-maintain-logistics-records-accordance-corporate` |
| Compute reporting metrics, such as on-time delivery rates, order fulfillment rates, or inventory turns | `onet-15902-compute-reporting-metrics-time-delivery` |
| Interpret data on logistics elements | `onet-15903-interpret-data-logistics-elements-availability` |
| Identify or procure needed resources to implement sustainability programs or projects | `onet-15974-identify-procure-resources-implement-sustainabili` |
| Identify, evaluate, or procure hardware or software for implementing online marketing campaigns | `onet-16175-identify-evaluate-procure-hardware-software` |
| Determine efficient and cost-effective methods of moving goods from one location to another | `onet-17681-efficient-cost-effective-methods-moving` |
| Calculate weight, volume, or cost of goods to be moved | `onet-17686-calculate-weight-volume-cost-goods` |
| Prepare shipping documentation, such as bills of lading, packing lists, dock receipts, or certificates of origin | `onet-17687-prepare-shipping-documentation-bills-lading` |
| Monitor or record locations of goods in transit | `onet-17692-monitor-record-locations-goods-transit` |
| Complete customs paperwork | `onet-17701-complete-customs-paperwork` |
| Coordinate recycling collection schedules to optimize service and efficiency | `onet-17891-coordinate-recycling-collection-schedules-optimiz` |
| Create or manage recycling operations budgets | `onet-17893-create-manage-recycling-operations-budgets` |
| Design community solid and hazardous waste management programs | `onet-17894-design-community-solid-hazardous-waste` |
| Prepare grant applications to fund recycling programs or program enhancements | `onet-17903-prepare-grant-applications-fund-recycling` |
| Schedule movement of recycling materials into and out of storage areas | `onet-17904-schedule-movement-recycling-out-storage` |
| Maintain logs of recycling materials received or shipped to processing companies | `onet-17907-maintain-logs-recycling-received-shipped` |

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
