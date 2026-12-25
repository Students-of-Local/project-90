---
name: med-lab-clia-pt-sdi-80pct-eval
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| CAP/CLIA Proficiency Testing peer summary to SDI & 80% challenge score | `med-lab-clia-pt-sdi-80pct-eval` |
| Coagulation PT seconds + lot ISI + MNPT geometric mean to exact INR calc | `med-lab-coag-inr-isi-mnpt-calc` |
| CLIA reagent/media receipt QC log (sterility, growth, temp, CoA) check | `med-lab-reagent-lot-verification` |
| LIS automated reflex-testing rules (order/result LOINC + threshold) lint | `med-lab-reflex-rule-table-validator` |
| Specimen collection-to-receipt timestamps & temp vs stability limit audit | `med-lab-specimen-stability-reject` |
| CLSI Clinical Laboratory Reagent Water (CLRW) resistivity & CFU/mL log | `med-lab-water-purity-clrw-monitor` |
| Levey-Jennings daily analyzer QC series to Westgard 1_2s/1_3s/2_2s/R_4s/10_x | `med-lab-westgard-multirule-qc` |
| Multi-plate clinical lab LIMS specimen barcode manifest to 96-well layout | `med-lims-accession-barcode-manifest` |
| TCGA/GDC Mutation Annotation Format (MAF) TSV columns & allele VAF audit | `med-maf-somatic-mutation-format` |
| Pharmacovigilance AE MedDRA LLT/PT/HLT/HLGT/SOC 8-digit hierarchy rollup | `med-meddra-8digit-soc-pt-rollup` |
| PubMed XML / NLM MeSH DescriptorUI (Dxxxxxx) & tree-number extractor | `med-mesh-descriptor-tree-parser` |
| Organism MIC / disk-diffusion mm values + CLSI M100 table to S/I/SDD/R | `med-micro-ast-clsi-m100-breakpoint` |
| FastQC/Picard/Samtools MultiQC JSON stats vs clinical NGS pipeline gate | `med-multiqc-ngs-acceptance-gate` |
| Proteomics MGF / mzML spectrum file precursor m/z, charge & RT audit | `med-mzml-mgf-proteomics-meta-lint` |
| NAACCR v24 XML/flat-file cancer registry data-item & range edit check | `med-naaccr-fixed-width-record-lint` |
| NCBI BioSample / SRA / GEO submission TSV to schema & zero-PHI check | `med-ncbi-biosample-sra-meta-lint` |
| NCPDP Telecommunication D.0 pharmacy claim segments to structured JSON | `med-ncpdp-d0-claim-segment-parse` |
| EMS ambulance run-sheet NEMSIS v3.5 XML mandatory element & eTimes lint | `med-nemsis-v35-ems-xml-validator` |
| Newick / NEXUS phylogenetic tree string balanced parens & taxon bijection | `med-newick-nexus-tree-taxa-lint` |
| Indexed NGS library nM concentrations to equimolar pool uL & final nM | `med-ngs-library-pooling-equimolar` |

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
