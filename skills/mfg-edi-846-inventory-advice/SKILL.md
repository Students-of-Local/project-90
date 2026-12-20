---
name: mfg-edi-846-inventory-advice
description: Route unstructured operational memos to 1 of 10 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| EDI X12 846 Inventory Inquiry/Advice to warehouse available-to-promise CSV | `mfg-edi-846-inventory-advice` |
| Retail EDI X12 852 Product Activity Data to store sell-through conservation | `mfg-edi-852-pos-activity-tie` |
| EDI X12 855 Ack vs original 850 PO to price, qty and ship-date delta JSON | `mfg-edi-855-po-ack-variance` |
| Raw EDI X12 856 ASN to HL hierarchy tree and SSCC-18 check-digit audit | `mfg-edi-856-asn-hl-tree-qa` |
| EDI X12 860 PO Change Request to line-level POC add/cancel/modify diff | `mfg-edi-860-po-change-delta` |
| Warehouse rack beam/upright ratings + pallet weights to bay overload audit | `mfg-pallet-rack-beam-load-qa` |
| Carton footprints + 48x40 GMA pallet to optimal rotated Ti-Hi pattern JSON | `mfg-pallet-tihi-overhang-opt` |
| Parcel manifest dims/weights vs invoice to DIM-divisor & AHS surcharge check | `mfg-parcel-dim-oversize-audit` |
| Daily outbound shipments to USPS Cubic, Ground Advantage, UPS & FedEx best rate | `mfg-parcel-multi-carrier-shop` |
| Port import pickups + empty returns to dual-transaction appointment schedule | `mfg-port-dual-turn-gate-opt` |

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
