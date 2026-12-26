---
name: n90-health-adm-03
description: Route healthcare terminology, pharmacy & EHR crosswalk memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Health Adm 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| CDC CVX vaccine + MVX manufacturer + VIS edition-date registry crosswalk | `med-cvx-mvx-vis-vaccine-crosswalk` |
| Cancer registry ICD-O-3 topography (Cxx.x) + morphology (xxxx/x) edits | `med-icdo3-topography-morphology-edit` |
| RxNorm SCD/SBD + NDC list to CDC opioid MME conversion factor lookup CSV | `med-rxnorm-opioid-mme-table-join` |
| Patient active med RXCUI list vs AGS Beers / STOPP tabular lookup flag | `med-rxnorm-beers-stoop-drug-flag` |
| EHR allergy text/code dump to RxNorm / UNII / SNOMED substance separation | `med-snomed-allergy-substance-class` |
| Pharmacy free-text/semi-structured Sig to NCPDP structured Sig XML/JSON | `med-ncpdp-structured-sig-json` |
| Public-health ELR RCTC reportable-condition LOINC/SNOMED trigger matcher | `med-elr-reportable-loinc-snomed-map` |
| Radiology local exam catalog to LOINC/RadLex Playbook RPID & modality map | `med-radlex-rid-dicom-modality-map` |
| Dental charting FDI two-digit (11-48/51-85) to Universal (1-32/A-T) map | `med-dental-fdi-to-universal-tooth` |
| EHR patient preferred-language list to strict IETF BCP-47 / ISO 639-2 | `med-bcp47-iso639-language-norm` |
| CMS eCQM annual specification ValueSet OID manifest vs VSAC release diff | `med-ecqm-hqmf-valueset-oid-audit` |
| SNOMED CT RF2 Full/Delta files by effectiveTime cutoff to clean Snapshot | `med-snomed-rf2-delta-to-snapshot` |
| EHR medication order-set RXCUIs vs NLM RXNATOMARCHIVE retired/remapped log | `med-rxnorm-rxcui-merge-retire-audit` |
| EHR SmartSet / order-set JSON embedded ICD-10/CPT/NDC deprecation scan | `med-ehr-order-set-deprecated-codes` |
| Historical encounter volume vs annual FY MS-DRG / CY CPT grouper diff | `med-drg-icd-cpt-annual-fy-cy-impact` |
| Lab specimen+analyte LOINC attributes to SNOMED CT observable crosswalk | `med-snomed-loinc-postcoord-mapping` |
| Medication allergy ingredient RXCUI vs structured drug-class table check | `med-allergy-cross-sensitivity-table` |
| Drug-drug interaction pair list vs explicit PDDI severity lookup table | `med-drug-interaction-ddi-table-join` |
| Medical transcription header metadata (MRN, DocType, Dict/Sign TS) SLA check | `med-dictation-transcription-sla-audit` |
| Behavioral-health EHR DSM-5/DSM-5-TR identifiers to valid ICD-10-CM F-code | `med-dsm5-to-icd10cm-fcode-crosswalk` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
