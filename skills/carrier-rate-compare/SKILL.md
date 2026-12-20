---
name: carrier-rate-compare
description: Route unstructured operational memos to 1 of 10 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Shipment batch + carrier rate tables to cheapest-eligible carrier CSV | `carrier-rate-compare` |
| Inbound truck ETA & unload-duration CSV to conflict-free dock schedule | `dock-door-appointment-grid` |
| Daily WMS pallet/bin snapshot CSV + 3PL rate card to storage invoice audit | `mfg-3pl-storage-snapshot-bill` |
| Contracted 70/30 dual-source rules + PO history CSV to allocation drift audit | `mfg-dual-source-split-audit` |
| Open order backlog + cartonization map to corrugated & void-fill reorder plan | `mfg-dunnage-corrugated-burn` |
| Historical demand vs forecast CSV to WAPE, MAPE, MAD, Bias & FVA scorecard | `mfg-forecast-wape-mape-bias` |
| Line daily usage, replenishment lead time & bin pack to Kanban card count | `mfg-kanban-loop-card-sizing` |
| Warehouse kitting orders + component lots to backflush & finished-lot trace | `mfg-kitting-workorder-genealogy` |
| Time-phased gross demand + open POs + on-hand to MRP planned-order table | `mfg-mrp-net-req-explosion` |
| Multi-item order dimensions + box suite to minimal-DIM cartonization manifest | `mfg-order-cartonization-opt` |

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
Example Intake: Historical demand vs forecast CSV to WAPE, MAPE, MAD, Bias & FVA scorecard
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"mfg-forecast-wape-mape-bias","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Multi-item order dimensions + box suite to minimal-DIM cartonization manifest
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"mfg-order-cartonization-opt","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Shipment batch + carrier rate tables to cheapest-eligible carrier CSV
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"carrier-rate-compare","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
