---
name: med-fhir-conceptmap-translate-check
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---
# Unstructured Memo Router & Field Extractor
Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.
## Subject to `workflow` Mapping
| Memo Subject / Request Title | `workflow` |
| --- | --- |
| FHIR R4 ConceptMap group/element equivalence mapping table coverage audit | `med-fhir-conceptmap-translate-check` |
| FHIR R4 Condition + AllergyIntolerance US Core status-invariant validator | `med-fhir-condition-allergy-invariant` |
| FHIR R4 Consent & Provenance target-reference, agent & timestamp audit | `med-fhir-consent-provenance-audit` |
| FHIR R4 Coverage & CoverageEligibilityResponse to 271 benefit matrix | `med-fhir-coverage-eligibility-map` |
| Da Vinci PAS $submit prior-auth FHIR Claim/Bundle vs X12 278 parity | `med-fhir-da-vinci-crd-dtr-pas-check` |
| FHIR resource JSON custom/standard extension URL & value[x] type lint | `med-fhir-extension-url-canonical` |
| FHIR Patient/$everything Bundle orphan-resource & compartment leak scanner | `med-fhir-graph-patient-everything` |
| FHIR R4 Immunization resource US Core CVX/MVX/lot/expiration validator | `med-fhir-immunization-cdc-profile` |
| FHIR DEQM MeasureReport JSON population counts (IP/Denom/Excl/Numer) tie | `med-fhir-measure-report-deqm-tie` |
| FHIR R4 MedicationRequest + Dispense + Admin RxNorm & dosage timing lint | `med-fhir-medicationrequest-dosage` |
| HL7 v2 ORM^O01 / OML^O21 lab order ORC-1 control & placer-filler sync | `med-hl7v2-orm-oml-order-control` |
| HL7 v2 ORU^R01 OBX typed values (NM/SN/CE/CWE/TX) & abnormal flag JSON | `med-hl7v2-oru-obx-typed-normalize` |
| HL7 v2 ORU^R01 message stream to flat patient-order-observation CSV | `med-hl7v2-oru-to-flat-obx-csv` |
| HL7 v2 PID-3 repeating CX identifier list disambiguator & OID check | `med-hl7v2-pid3-cx-assigning-auth` |
| HL7 v2 message interface transform input vs output field-loss detector | `med-hl7v2-pipe-truncation-diff` |
| Qualitative/semiquantitative ELISA assay OD CSV to S/CO index & equivocal | `med-lab-elisa-cutoff-index-flag` |
| LAL kinetic bacterial-endotoxin assay CSV to EU/mL & 50-200% PPC spike | `med-lab-endotoxin-lal-ppc-recovery` |
| CLSI EP17 blank & low-concentration replicate matrix to LoB, LoD & LoQ | `med-lab-ep17-lob-lod-loq-calc` |
| CLSI EP5/EP15 5x5 replicate precision matrix to within-run & total CV% | `med-lab-ep5-precision-cv-anova` |
| Ultra-low -80C freezer & LN2 sensor CSV to min/max/mean & alarm duration | `med-lab-freezer-ultralow-excursion` |
LAL/endotoxin/PPC/EU/mL routes to `med-lab-endotoxin-lal-ppc-recovery`; ELISA/OD/S-CO routes to `med-lab-elisa-cutoff-index-flag`.
## Extraction Rules
1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore lead-in lines (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
- NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
- NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
- Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null. Unquoted plain words (`completed`, `active`, `NW`, `P100`, `mg/dL`) stay JSON strings.
- `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
- `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.
## Examples (format only, never copy these sample keys into real outputs)
Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: id,name,status
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3
- psi_in: 45
Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3,"psi_in":45}}
Input:
Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="
Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}
Input:
Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.
Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}
Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)
Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
