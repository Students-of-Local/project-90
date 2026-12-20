---
name: med-uscdi-v4-data-class-compliance
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| EHR clinical export dataset vs USCDI v4 required vocabularies & classes | `med-uscdi-v4-data-class-compliance` |
| Multiallelic & un-normalized VCF records + FASTA ref to canonical split | `med-vcf-multiallelic-left-norm` |
| Family trio VCF (Proband/Mother/Father) + PED file to Mendelian error % | `med-vcf-trio-mendelian-violation` |
| VCF v4.2/v4.3 variant file metadata headers, REF/ALT & GT call-rate lint | `med-vcf-v43-header-column-lint` |
| EHR vital-signs flowsheet export to F/C, lb/kg, in/cm & timestamp lint | `med-vitals-flowsheet-unit-scrubber` |
| WHO ATC 7-char classification parser & Defined Daily Dose (DDD) unit calc | `med-who-atc-7char-hierarchy-ddd` |
| Clinical trial CM medication log to WHODrug C3/B3 ATC & drug-code tieout | `med-whodrug-c3-b3-medication-join` |
| X12 276 Claim Status Inquiry & 277 Response TRN/STC correlation table | `med-x12-276-277-claim-status-pair` |
| X12 820 Payroll/Group Premium Remittance RMR/ENT/ADX member tieout | `med-x12-820-premium-remit-tieout` |
| Prepare reports or recommendations, based upon research outcomes | `onet-12929-prepare-reports-recommendations-upon-research` |
| Write technical papers or reports or prepare standards and specifications for processes, facilities, products | `onet-1511-write-technical-papers-reports-prepare` |
| Establish or monitor quality assurance programs or activities to ensure the accuracy of laboratory results | `onet-15232-establish-monitor-quality-assurance-programs` |
| Maintain files, such as hazardous waste databases, chemical usage data, personnel exposure information | `onet-1561-maintain-files-hazardous-waste-databases` |
| Analyze large molecular datasets | `onet-16795-analyze-large-molecular-datasets-raw` |
| Maintain laboratory notebooks that record research methods, procedures, and results | `onet-16832-maintain-laboratory-notebooks-record-research` |
| Review data from contract laboratories to ensure accuracy and regulatory compliance | `onet-16968-review-data-contract-laboratories-accuracy` |
| Compile laboratory test data and perform appropriate analyses | `onet-16979-compile-laboratory-test-data-perform` |
| Review cases by analyzing autopsies, laboratory findings, or case investigation reports | `onet-17178-review-cases-analyzing-autopsies-laboratory` |
| Write pathology reports summarizing analyses, results, and conclusions | `onet-17190-write-pathology-reports-summarizing-analyses` |
| Design or use surveillance tools, such as screening, lab reports, and vital records, to identify health risks | `onet-17218-design-use-surveillance-tools-screening` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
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
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
