---
name: n93-health-adm-02
description: Route SNOMED/ICD-10, OMOP CDM, NHSN AU/AR, UCUM, WHO ICF, RxNorm/MED-RT, NDC, Tall Man, HL7 v2 SIU/QBP/RDE/TS, and FHIR CARIN/Bulk memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 Health Adm 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| SNOMED CT to ICD-10-CM NLM RF2 extended map deterministic rule evaluator | `med-snomed-to-icd10-rf2-map-eval` |
| OMOP CDM CONCEPT / CONCEPT_RELATIONSHIP / CONCEPT_ANCESTOR CSV audit | `med-omop-cdm-vocab-integrity-audit` |
| CDC NHSN Antimicrobial Use (AU) & Resistance (AR) CDA/CSV format audit | `med-nhsn-au-ar-cda-antimicrobial` |
| Multi-lab biomarker CSV with mixed units (mg/dL, mmol/L, g/L) to SI/US | `med-ucum-lab-ref-range-unit-unify` |
| Unstructured clinic CSV/Excel code column to typed ICD/CPT/LOINC/NDC JSON | `med-messy-spreadsheet-code-scrubber` |
| Rehab assessment WHO ICF (b/s/d/e) code & 0-4 qualifier syntax validator | `med-icf-who-functioning-qualifier` |
| VA/NLM MED-RT XML medication concepts to MoA / PE / EPC class rollup | `med-rxnorm-med-rt-mechanism-map` |
| EHR surgical/procedure log SNOMED CT codes to candidate CPT crosswalk audit | `med-snomed-to-cpt-procedure-crosswalk` |
| FDA NDC package CSV to normalized base-unit quantity (mL/g/EA/IU) table | `med-ndc-package-size-unit-norm` |
| Hospital pharmacy formulary drug-name list to ISMP Tall Man lettering lint | `med-rxnorm-tallman-lettering-lint` |
| Infusion pump drug library CSV dosing-rate UCUM syntax & range check | `med-ucum-dose-rate-unit-validate` |
| SNOMED CT RF2 Simple/Extended Reference Set TSV membership & active audit | `med-snomed-refset-tsv-membership` |
| Hospital P&T drug formulary RXCUI list to VA Drug Class & ATC level rollup | `med-rxnorm-formulary-class-va-atc` |
| FHIR CodeSystem JSON v1 vs v2 release diff to ConceptMap migration table | `med-terminology-fhir-cs-diff-report` |
| HL7 v2 SIU^S12..S26 scheduling SCH/AIG/AIL/AIP slot & overlap detector | `med-hl7v2-siu-appointment-collision` |
| HL7 v2 QBP^Q11 immunization query & RSP^K11 response QPD/MSA correlator | `med-hl7v2-qbp-q11-rsp-k11-match` |
| HL7 v2 RDE^O11 / RAS^O17 pharmacy order/admin RXE/RXR/RXC/RXA parser | `med-hl7v2-rde-ras-pharmacy-parse` |
| HL7 v2 TS timestamps (YYYYMMDDHHMMSS.ssss+/-ZZZZ) to strict ISO-8601 | `med-hl7v2-ts-timezone-iso8601-norm` |
| FHIR R4 CARIN BlueButton ExplanationOfBenefit cent & slice reconciliation | `med-fhir-carin-bb-eob-reconcile` |
| Bulk FHIR ($export) manifest JSON + NDJSON files cross-resource integrity | `med-fhir-bulk-ndjson-export-audit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a|b"`) -> JSON string `"a|b"` with NO inner backslash quotes (never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
