---
name: fin-ap-early-term-buyout-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Cancelled vendor contract + remaining term months + buyout % to exit accrual | `fin-ap-early-term-buyout-calc` |
| Landlord annual NNN CAM reconciliation vs lease pro-rata % & cap to audit JSON | `fin-ap-lease-cam-trueup-audit` |
| Law firm LEDES 1998B billing file + engagement rates to UTBMS & cap audit | `fin-ap-ledes-legal-bill-audit` |
| Carrier LTL reweigh/reclass invoice vs master SKU weights to dispute JSON | `fin-ap-ltl-reweigh-nmfc-dispute` |
| Unpaid vendor vouchers & GRNI vs GL 2000 payables control reconciliation | `fin-ap-subledger-gl-tieout` |
| EU/UK employee T&E receipt ledger to reclaimable VAT vs non-recoverable split | `fin-ap-tne-vat-reclaim-split` |
| Supplier OTIF/defect scorecard + SLA penalty tiers to AP deduction memo JSON | `fin-ap-vendor-sla-penalty-memo` |
| Vendor-Managed Inventory (VMI) bin scans + contract min/max to AP bill | `fin-ap-vmi-bin-replenish-bill` |
| NACHA ACH return codes (R01/R09) + state fee caps to retry & NSF fee ledger | `fin-ar-ach-r01-r09-retry-fee` |
| Annual vs monthly quote + upfront pay discount % to cash & deferred rev JE | `fin-ar-annual-prepay-discount-je` |
| Written-off taxed customer invoices + state bad-debt tax rules to tax recovery | `fin-ar-bad-debt-sales-tax-rec` |
| Site decommissioning cost + credit-adjusted rate to ARO PV & accretion JE | `fin-gl-aro-asc410-accretion` |
| Pretax GAAP income + perm/temp M-1 diffs + rates to ASC 740 provision & ETR | `fin-gl-asc740-tax-prov-etr` |
| Unadjusted TB + audit grouping map + PBC/AJE entries to audit lead sheets | `fin-gl-audit-tb-leadsheet-map` |
| Bill.com/Ramp AP clearing account vs ACH pulls & voided-check credits tie | `fin-gl-bill-ramp-ap-clearing` |
| Review filed tax returns to determine whether claimed tax credits and deductions are allowed by law | `onet-5296-review-filed-tax-returns-whether` |
| Review selected tax returns to determine the nature and extent of audits to be performed on them | `onet-5297-review-selected-tax-returns-nature` |
| Enter tax return information into computers for processing | `onet-5298-enter-tax-return-computers-processing` |
| Examine accounting systems and records to determine whether accounting methods used were appropriate and | `onet-5299-examine-accounting-records-whether-accounting` |
| Check tax forms to verify that names and taxpayer identification numbers are correct | `onet-5302-check-tax-forms-verify-names` |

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
Example Intake: Written-off taxed customer invoices + state bad-debt tax rules to tax recovery
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"fin-ar-bad-debt-sales-tax-rec","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Check tax forms to verify that names and taxpayer identification numbers are correct
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-5302-check-tax-forms-verify-names","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Cancelled vendor contract + remaining term months + buyout % to exit accrual
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"fin-ap-early-term-buyout-calc","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
