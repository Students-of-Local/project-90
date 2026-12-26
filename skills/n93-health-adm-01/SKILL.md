---
name: n93-health-adm-01
description: Route ICD-10/11, HCPCS, CPT preventive/prolonged/pathology/PC-TC/eyelid, DEA, HIN, GS1 GLN, FDA FEI, ISBT 128, NDC, RxNorm & SNOMED memos to 1 of 20 deterministic workflows.
---

# N93 Health Adm 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| ICD-10-CM diagnosis batch to AHRQ CCSR body-system category rollup CSV | `med-icd10cm-ccsr-category-rollup` |
| ICD-11 MMS stem & post-coordination cluster (& / /) syntax validator | `med-icd11-mms-postcoord-parser` |
| HCPCS Level II [A-V][0-9]{4} code batch to CMS class & validity audit | `med-hcpcs-level2-alpha-class-route` |
| Preventive medicine 99381-99397 claims vs exact patient age on DOS | `med-cpt-preventive-age-band-match` |
| Prolonged outpatient E/M 99417 (AMA) vs G2212 (CMS Medicare) payer router | `med-cpt-prolonged-99417-vs-g2212` |
| Clinical pathology consultation 80503-80506 complexity/time tier validator | `med-cpt-pathology-80503-80506-tier` |
| CMS MPFS PC/TC indicator (0..9) vs CPT modifier 26 & TC validity matrix | `med-cpt-modifier-tc-26-pc-tc-ind` |
| Ophthalmic eyelid CPTs to E1/E2/E3/E4 anatomical modifier parity check | `med-cpt-ophthalmology-e1-e4-eyelid-mod` |
| 9-char DEA registration number prefix, last-name initial & mod-10 audit | `med-dea-number-9char-checksum` |
| Controlled substance Schedule II-V Rx vs prescriber DEA schedule roster | `med-dea-schedule-privilege-match` |
| 9-character Health Industry Number (HIN) base-36 Mod-36 check-char audit | `med-hin-9char-facility-checksum` |
| 13-digit GS1 Global Location Number (GLN) Mod-10 check-digit validator | `med-gs1-gln-13digit-location-check` |
| FDA Establishment Identifier (FEI) & labeler-code supplier audit table | `med-fda-fei-establishment-id-lint` |
| Blood-bank ISBT 128 Facility Identification Number (FIN) & ISO Mod 37-2 | `med-isbt128-facility-fin-check` |
| NDC-11 inventory CSV to RxNorm RXCUI & FDA DailyMed SPL set-ID crosswalk | `med-ndc-to-rxnorm-spl-crosswalk` |
| RxNorm clinical drug strings (SCD/SBD/GPCK/BPCK) to ingredient/strength | `med-rxnorm-tty-dose-form-parse` |
| Medication list RXCUI (SBD/SCD) to base Ingredient (IN/MIN) via RXNREL | `med-rxnorm-active-ingredient-rollup` |
| SNOMED CT SCTID (6-18 digits) Verhoeff check-digit & partition validator | `med-snomed-sctid-verhoeff-check` |
| SNOMED CT RF2 snapshot (Concept/Description/Relationship TSV) ref integrity | `med-snomed-rf2-referential-lint` |
| SNOMED CT Expression Constraint Language (ECL) expression syntax validator | `med-snomed-ecl-syntax-lint` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
