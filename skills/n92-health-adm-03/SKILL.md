---
name: n92-health-adm-03
description: Route FHIR R4, SMART, C-CDA R2.1, TEFCA, Direct, DICOM UID, NCPDP D.0/SCRIPT, and X12 834 healthcare memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 Health Adm 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| FHIR R4 CapabilityStatement (/metadata) vs US Core & SMART requirements | `med-fhir-capabilitystatement-lint` |
| SMART on FHIR /.well-known/smart-configuration JSON & scope validator | `med-smart-wellknown-config-lint` |
| Source HL7 v2 ORU/ADT JSON vs converted FHIR R4 Bundle field-parity check | `med-hl7v2-to-fhir-r4-bundle-parity` |
| FHIR R4 Bundle duplicate Patient/Practitioner entries to lossless dedup | `med-fhir-bundle-entity-dedup-merge` |
| International Patient Summary (IPS) FHIR Bundle Composition section check | `med-fhir-composition-ips-sections` |
| C-CDA R2.1 CCD XML required templateIds & section LOINC presence audit | `med-ccda-ccd-required-sections` |
| C-CDA XML <text> ID attributes vs <originalText><reference> bijection | `med-ccda-narrative-entry-id-biject` |
| C-CDA TS/IVL_TS effectiveTime (YYYYMMDDHHMMSS-ZZZZ) to ISO-8601 & bounds | `med-ccda-effectivetime-iso8601` |
| C-CDA XML nullFlavor (UNK/NI/MSK/NA/ASKU/NASK) conformance & value check | `med-ccda-nullflavor-conformance` |
| C-CDA Discharge/Referral/Progress Note header OID & authenticator lint | `med-ccda-header-custodian-author` |
| C-CDA Medication section <substanceAdministration> dose & PIVL_TS parser | `med-ccda-med-section-pivl-extract` |
| C-CDA Results section <organizer>/<observation> LOINC & ref-range CSV | `med-ccda-lab-results-organizer-csv` |
| TEFCA QHIN / Carequality RCE directory XML/JSON OID & TLS endpoint lint | `med-tefca-qhin-directory-endpoint` |
| Multi-facility C-CDA CCD documents per patient to deduplicated timeline JSON | `med-ccda-dedup-patient-timeline` |
| C-CDA Procedures section <participantRole> UDI carrier string extractor | `med-ccda-implant-udi-device-extract` |
| Direct HISP address directory & DNS/LDAP trust-anchor certificate audit | `med-direct-smime-address-trust-lint` |
| DICOM metadata tag dump to UID syntax & Study/Series/SOP hierarchy audit | `med-dicom-uid-hierarchy-audit` |
| NCPDP D.0 EBCDIC signed-overpunch numeric dollar fields to exact cents | `med-ncpdp-d0-overpunch-signed-cents` |
| NCPDP SCRIPT v2017071 NewRx/RxChange/CancelRx/RxFill XML schema lint | `med-ncpdp-script-newrx-xml-lint` |
| X12 834 Benefit Enrollment file (INS/DTP/HD/REF*0F) to member delta CSV | `med-x12-834-benefit-enroll-parse` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `""a:1|b:2""`, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
