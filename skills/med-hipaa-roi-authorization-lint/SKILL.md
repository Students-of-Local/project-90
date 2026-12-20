---
name: med-hipaa-roi-authorization-lint
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| HIPAA 45 CFR 164.508 Release of Information (ROI) form field validator | `med-hipaa-roi-authorization-lint` |
| Privacy compliance investigation ticket log to SLA & closure tracking | `med-hipaa-sanction-policy-log-audit` |
| HIPAA Security Risk Analysis (45 CFR 164.308) asset likelihood x impact | `med-hipaa-sra-risk-register-matrix` |
| Active hospital/clinic staff roster vs annual HIPAA privacy/security LMS | `med-hipaa-training-completion-roster` |
| HR employee termination timestamps vs EHR/VPN account disablement audit | `med-hipaa-user-termination-deprov` |
| Clinical endpoint inventory (MDM/EDR) vs ePHI full-disk encryption audit | `med-hipaa-workstation-encryption-tie` |
| 21st Century Cures EVV home-care clock-in/out GPS & service-code audit | `med-home-health-evv-gps-visit-audit` |
| Home Health 30-day PDGM period visits vs LUPA threshold payment calculator | `med-home-health-pdgm-lupa-calc` |
| Home health Notice of Admission (NOA) 5-calendar-day timely-filing calc | `med-home-health-rap-noa-5day-audit` |
| Annual CMS hospice aggregate cap (beneficiary count * statutory cap) math | `med-hospice-cap-aggregate-calc` |
| 7th-character ICD-10-CM codes to mandatory 'X' placeholder padding lint | `med-icd10cm-placeholder-x-pad` |
| Inpatient diagnosis POA indicator (Y/N/U/W/1) vs CMS POA-exempt list | `med-icd10cm-poa-exempt-validator` |
| Mixed ICD-10-CM code list to strict syntax & dot-position normalizer | `med-icd10cm-syntax-dot-normalize` |
| Historical ICD-9-CM to ICD-10-CM CMS GEMs crosswalk resolver & flagger | `med-icd10cm-to-icd9-gems-crosswalk` |
| Obstetric O-chapter ICD-10-CM trimester digit vs Z3A gestational weeks | `med-icd10cm-trimester-gest-week` |
| Acute-to-PAC transfer DRG geometric mean LOS to per-diem proration cents | `med-inpatient-transfer-drg-math` |
| VRI/OPI/in-person medical interpreter session logs vs vendor invoice tie | `med-interpreter-vendor-invoice-tie` |
| Inpatient Psychiatric Facility (IPF) day 1-22 variable per-diem & ECT calc | `med-ipf-perdiem-ect-ed-adjust` |
| IV sterile admixture additive mL + base bag overfill to final mOsm/L & vol | `med-iv-admixture-overfill-osmolarity` |
| Daily bank lockbox deposit batches vs 835 ERA & POS cash posting log | `med-lockbox-era-cash-tieout` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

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
