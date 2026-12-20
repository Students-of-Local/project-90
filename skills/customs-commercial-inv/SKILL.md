---
name: customs-commercial-inv
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Export shipment items to HS-code & Incoterms commercial invoice JSON | `customs-commercial-inv` |
| Raw X12 EDI 850/810/856 segments to schema-verified order/ASN JSON | `edi-850-po-to-json` |
| Mixed-SKU upright/fragile cartons to 3D container packing coordinate manifest | `mfg-3d-binpack-orientation-plan` |
| Diagnostic specimen manifest to Category A UN2814 vs Category B UN3373 audit | `mfg-cat-a-b-bio-triple-pack` |
| CBP Form 7501 line values to ad-valorem duty, MPF cap and HMF cent tie-out | `mfg-cbp-7501-mpf-hmf-calc` |
| Hazardous chemical mixture % & shipment weight to CERCLA RQ trigger calc | `mfg-cercla-rq-mixture-calc` |
| Import 7501 entries + export BOLs to 99% duty-drawback claim worksheet | `mfg-duty-drawback-99pct-claim` |
| Daily DVIR inspection logs to safety-critical OOS hold & mechanic sign-off QA | `mfg-dvir-oos-defect-clearance` |
| Export order SKUs + destination ISO country to ECCN & Commerce Country Chart QA | `mfg-eccn-ear99-license-screen` |
| Fleet tire inspection log to 4/32 steer, 2/32 drive & dual-mismatch OOS audit | `mfg-fleet-tire-tread-psi-audit` |
| ELD driver duty-status logs to FMCSA 11-hr drive, 14-hr window & 30m break audit | `mfg-fmcsa-eld-hos-11-14-audit` |
| MHE shift pre-use inspection & battery-swap logs to OSHA compliance audit | `mfg-forklift-battery-osha-log` |
| FTL dispatch GPS arrival/depart logs + ratecon to stop-off & detention bill | `mfg-ftl-multistop-detention-calc` |
| DOE/carrier weekly fuel index table + invoices to FSC % overcharge audit | `mfg-fuel-surcharge-index-audit` |
| Order payment timestamps vs carrier pickup scans to same-day SLA compliance | `mfg-fulfillment-sla-cutoff-qa` |
| GS1-128 barcode strings & ZPL templates to Application Identifier lint | `mfg-gs1-128-zpl-label-lint` |
| Month-end intercompany ship vs receive logs to GL Inventory-in-Transit tie | `mfg-intercompany-in-transit-tie` |
| Ocean import shipment file to CBP ISF 10+2 element and 24-hr deadline audit | `mfg-isf-10plus2-deadline-audit` |
| Ocean container cargo plan to SOLAS VGM, door-clearance & floor kg/m load | `mfg-iso-container-vgm-floorload` |
| Pallet/crate supplier certs + shipment log to ISPM-15 HT stamp compliance | `mfg-ispm15-wood-packaging-audit` |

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
