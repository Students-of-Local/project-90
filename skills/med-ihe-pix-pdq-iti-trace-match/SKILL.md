---
name: med-ihe-pix-pdq-iti-trace-match
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| IHE PIXm/PDQm & PIX/PDQ HL7/FHIR query-response trace audit table | `med-ihe-pix-pdq-iti-trace-match` |
| Direct Secure Messaging / IHE XDM ZIP package METADATA.XML & hash audit | `med-ihe-xdm-direct-zip-validator` |
| IHE XDS.b ProvideAndRegister ebXML submission-set & UUID/OID audit | `med-ihe-xdsb-ebxml-submission-lint` |
| Illumina SampleSheet.csv (v1/v2) index-barcode Hamming-distance collision | `med-illumina-samplesheet-hamming` |
| Active IRB study registry CSV to continuing-review .ics & enrollment cap | `med-irb-continuing-review-cap-ics` |
| ICH Q1A stability timepoint assay CSV (0/3/6/12/24m) to trend & spec check | `med-lab-stability-ich-q1a-shelf-life` |
| LIS specimen accession-receive-verify log to p50/p90/p95 TAT & % on-time | `med-lab-tat-percentile-stat-routine` |
| Mycobacteriology AFB smear 24h & TB PCR/culture reporting SLA audit | `med-lab-tb-afbsmear-culture-tat` |
| Lab NIST-traceable thermometer calibration certificate offset adjustment | `med-lab-thermometer-nist-cal-offset` |
| Urine drug screen immunoassay positives vs LC-MS/MS confirmatory & SVT | `med-lab-toxicology-uds-lcms-reflex` |
| Sample pooling/normalization spec to Hamilton/Tecan/Opentrons worklist | `med-lims-liquid-handler-worklist` |
| Hospital LIS test compendium table (Code/CPT/LOINC/Container/Temp) lint | `med-lis-compendium-interface-audit` |
| LOINC code ([0-9]{1,5}-[0-9]) Luhn/Mod-10 check-digit & 6-part axis lint | `med-loinc-code-mod10-check-digit` |
| Clinical document header codes to LOINC Document Ontology 5-axis table | `med-loinc-document-ontology-class` |
| Hospital LIS local test compendium vs LOINC System/Scale/Property check | `med-loinc-local-compendium-audit` |
| LOINC PanelAndForms hierarchy tree vs lab battery child-test completeness | `med-loinc-panel-hierarchy-tree-check` |
| LOINC Order-Only vs Observation-Only vs Both classification audit for EHR | `med-loinc-panel-order-obs-split` |
| LIS lab test catalog LOINC-to-CPT billing map consistency & unit audit | `med-loinc-to-cpt-lab-mapping-check` |
| Inbound HL7 OBX-6 / FHIR Observation units CSV to valid UCUM canonical | `med-loinc-ucum-hl7-result-unit-audit` |
| LOINC observation Property (MCnc/SCnc/NCnc/Entitic) vs UCUM unit check | `med-loinc-ucum-property-unit-check` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields -- if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
