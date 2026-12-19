---
name: med-cpt-addon-plus-orphan-check
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| CPT add-on (+) procedures vs required primary CPT on same patient & DOS | `med-cpt-addon-plus-orphan-check` |
| Surgical CPT code batch to ASA Anesthesia Crosswalk base-unit table | `med-cpt-asa-crosswalk-anesthesia` |
| Claims CPT/HCPCS utilization table to CMS RBCS/BETOS service rollup | `med-cpt-betos-rbcs-category-rollup` |
| Mixed CPT code list to Category I / II (F) / III (T) / PLA (U) classifier | `med-cpt-category-1-2-3-pla-router` |
| Finger/toe procedure CPTs to FA-F9 / TA-T9 anatomical modifier audit | `med-cpt-digit-fa-f9-ta-t9-mod-check` |
| Unstructured paper EOB text extract to canonical 835-schema JSON | `med-eob-paper-text-to-835-json` |
| X12 835 ERA allowed amounts vs payer fee-schedule underpayment audit | `med-era-contract-variance-audit` |
| X12 835 PR-1/2/3 patient responsibility vs 271 eligibility benefit check | `med-era-patient-resp-cap-check` |
| ESRD dialysis treatments + patient age/onset/BSA + TDAPA add-on rate math | `med-esrd-pps-dialysis-tdapa` |
| Hospital NFPA 99/110 generator load-test, fire-drill & sprinkler .ics | `med-facility-generator-life-safety-ics` |
| SNF stay days + PDPM PT/OT/SLP/Nursing/NTA case-mix groups to daily rate tie | `med-snf-pdpm-variable-perdiem` |
| Sterile Processing (SPD) steam autoclave cycle temp/pressure/BI log audit | `med-spd-autoclave-sterilization-log` |
| Outpatient clinic-to-central-lab courier pickup/dropoff timestamps & temp | `med-specimen-courier-route-sla-check` |
| Physician vs APP split/shared E/M logged minutes to billing-NPI selector | `med-split-shared-em-time-audit` |
| Co-managed surgical care modifiers 54/55/56 post-op day split & cent tieout | `med-split-surgical-54-55-56-prorate` |
| Clinician state MD/DO/RN/PharmD license roster to format & renewal audit | `med-state-license-expiry-regex-audit` |
| Third-party liability / auto PIP medical lien ledger to settlement proration | `med-subrogation-lien-proration` |
| Hospital central-supply UDI/GTIN bin counts vs par-level & sub crosswalk | `med-supply-chain-par-udi-reorder` |
| Assistant-at-surgery modifier 80/81/82/AS 16% MPFS fee & indicator check | `med-surgical-assistant-80-82-fee` |
| IV antimicrobial infusion timestamps vs lab trough draw-window compliance | `med-tdm-vancomycin-draw-window-audit` |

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
Example Intake: SNF stay days + PDPM PT/OT/SLP/Nursing/NTA case-mix groups to daily rate tie
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"med-snf-pdpm-variable-perdiem","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: IV antimicrobial infusion timestamps vs lab trough draw-window compliance
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"med-tdm-vancomycin-draw-window-audit","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: CPT add-on (+) procedures vs required primary CPT on same patient & DOS
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"med-cpt-addon-plus-orphan-check","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
