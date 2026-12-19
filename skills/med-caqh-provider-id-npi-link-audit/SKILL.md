---
name: med-caqh-provider-id-npi-link-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| CAQH ProView 8-digit provider ID vs NPPES NPI & DEA cross-file reconciliation | `med-caqh-provider-id-npi-link-audit` |
| Condition Code 44 inpatient-to-outpatient status conversion billing split | `med-cc44-obs-to-inpatient-split` |
| CMS Certification Number (CCN/OSCAR 6-char) state & facility-type parser | `med-ccn-oscar-6char-facility-parse` |
| Clinical documentation improvement (CDI) query log to SLA & impact CSV | `med-cdi-query-sla-aging-tracker` |
| Dental-medical crossover claim CDT D-codes to required ICD-10-CM check | `med-cdt-to-icd10cm-dental-dx-pair` |
| Encounter DOS vs charge-entry post date CSV to provider lag-days & cutoff | `med-charge-lag-days-cutoff-audit` |
| First post-discharge patient statement dates to 120d/240d 501(r) timeline | `med-charity-eca-120-240-clock` |
| HIM inpatient chart deficiency log vs 30-day CMS CoP completion deadline | `med-chart-deficiency-30d-cop-tracker` |
| Front-desk copay check-in receipts vs EHR arrival log collection-rate audit | `med-clinic-copay-pos-collection-tie` |
| Daily EHR patient payment log vs merchant processor settlement & fee tie | `med-clinic-credit-card-merchant-tie` |
| Pre-service surgical/procedure patient deposits vs post-adjudication refund | `med-clinic-room-deposit-reconcile` |
| Outpatient exam-room RTLS timestamps (arrive -> intake -> provider -> out) | `med-clinic-room-turnover-throughput` |
| Provider clinic schedule templates vs FTE hours & double-book collision | `med-clinic-template-slot-capacity` |
| Patient portal/phone message queue timestamps to business-hour SLA rollup | `med-clinic-triage-inbox-sla-metrics` |
| Billing adjustment & bad-debt write-off batch vs tiered approval authority | `med-clinic-writeoff-approval-matrix` |
| Unusual procedural services modifier 22 attachment & surgical-time delta | `med-cpt-modifier-22-increased-proc` |
| Post-op E/M modifier 24 claims ICD-10 diagnosis vs surgical code conflict | `med-cpt-modifier-24-unrelated-em-audit` |
| Mandated-service modifier 32 claims payer/court-order documentation check | `med-cpt-modifier-32-mandated-check` |
| Reduced-service mod 52 vs discontinued mod 53 vs modifier 73/74 check | `med-cpt-modifier-52-53-reduced-check` |
| Outside reference-lab modifier 90 vs billing-entity CLIA ID mismatch check | `med-cpt-modifier-90-reference-lab` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys, drop bullets, rename keys, or compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: CMS Certification Number (CCN/OSCAR 6-char) state & facility-type parser
Reference parameters:
- ccn: "014100"

Output:
{"workflow":"med-ccn-oscar-6char-facility-parse","fields":{"ccn":"014100"}}

Input:
Example Intake: Outside reference-lab modifier 90 vs billing-entity CLIA ID mismatch check
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"med-cpt-modifier-90-reference-lab","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: CAQH ProView 8-digit provider ID vs NPPES NPI & DEA cross-file reconciliation
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"med-caqh-provider-id-npi-link-audit","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
