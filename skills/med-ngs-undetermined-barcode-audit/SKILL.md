---
name: med-ngs-undetermined-barcode-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Demultiplexing Undetermined_R1 index histogram vs expected SampleSheet | `med-ngs-undetermined-barcode-audit` |
| Coded nursing care-plan export to NANDA-I / NIC / NOC code syntax & link | `med-nursing-nanda-nic-noc-careplan-lint` |
| PCR primer/probe order sheet to GC%, Tm nearest-neighbor & homopolymer QA | `med-oligo-primer-probe-qc-lint` |
| OMOP SOURCE_TO_CONCEPT_MAP ETL table coverage & target validity check | `med-omop-source-to-concept-map-lint` |
| Home-health / community nursing Omaha System export to 4-domain code audit | `med-oms-omaha-system-code-audit` |
| Open mHealth / IEEE 11073 health device telemetry JSON to schema & UCUM | `med-open-mhealth-ieee11073-norm` |
| Clinical study author/PI 16-digit ORCID ID ISO 7064 Mod 11-2 check-digit | `med-orcid-researcher-mod11-2-check` |
| HIM duplicate-MRN merge/unmerge ticket log vs EHR master index audit | `med-patient-merge-audit-trail-check` |
| Patient portal proxy-access roster vs state minor-consent age cutoff matrix | `med-patient-portal-minor-proxy-rules` |
| PDB / mmCIF macromolecular coordinate file chain, occupancy & B-factor QA | `med-pdb-mmcif-coord-header-lint` |
| Privacy-Preserving Record Linkage (PPRL) salted Bloom-filter token audit | `med-pprl-bloom-filter-hash-lint` |
| SAM/flagstat alignment flags (0x1..0x800) to mapped, dup & pair breakdown | `med-sam-bitwise-flag-metrics-audit` |
| SAM alignment records & @HD/@SQ/@RG/@PG header to CIGAR length parity | `med-sam-cigar-seq-length-parity` |
| SDOH screening responses (PRAPARE/AHC-HRSN) to Gravity LOINC + Z55-Z65 map | `med-sdoh-gravity-loinc-zcode-map` |
| Single-cell 10x MatrixMarket (.mtx + barcodes.tsv + features.tsv) check | `med-singlecell-10x-mtx-barcodes-lint` |
| Clinical trial verified CRF visit log vs site CTA milestone payout invoice | `med-trial-site-milestone-invoice-tie` |
| Research participant reimbursement log to calendar-year $600 W-9 alert | `med-trial-subject-stipend-600-1099` |
| UCUM unit expression parser, SI dimensional check & exact scalar convert | `med-ucum-expression-dim-convert` |
| Medical device UDI barcode (GS1 GTIN-14 / HIBCC / ISBT-128) DI+PI parser | `med-udi-gs1-hibcc-isbt-parser` |
| UMLS pipe-delimited MRCONSO.RRF + MRSTY.RRF CUI/SAB/STY subgraph builder | `med-umls-rrf-mrconso-mrsty-extract` |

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
