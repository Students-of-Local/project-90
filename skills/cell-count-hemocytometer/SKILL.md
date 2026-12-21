---
name: cell-count-hemocytometer
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Hemocytometer quadrant counts + dilution factor to cells/mL & viability % | `cell-count-hemocytometer` |
| Clinic superbill text to ICD-10/CPT/NPI check-digit & total-verified JSON | `dental-medical-superbill` |
| Research informed-consent draft to Flesch-Kincaid grade & 45 CFR 46 check | `irb-consent-readability` |
| Multi-step wet-lab assay protocol to parallel benchtop timeline & timers | `lab-protocol-timer-plan` |
| Residency duty-hour logs vs ACGME 80h/wk, 24+4h shift & 1-in-7 rules | `med-acgme-resident-duty-hours-audit` |
| Student immunization dates + DOB vs CDC ACIP min-age & min-interval table | `med-acip-school-vax-interval-check` |
| Automated Dispensing Cabinet (ADC) bin counts & waste-witness audit log | `med-adc-pyxis-discrepancy-witness-log` |
| Air ambulance fixed-wing/rotary base + statute-mile A0435/A0436 math | `med-ambulance-air-a0430-a0431-calc` |
| EMS trip loaded miles + base A0425-A0434 code to exact charge & Medicare fee | `med-ambulance-mileage-hcpcs-calc` |
| SNF consolidated billing exclusion check on ambulance & Part B claims | `med-ambulance-part-b-vs-snf-cb` |
| Anesthesiologist concurrent CRNA cases to QK/QX/QY/QZ modifier & ratio | `med-anesthesia-concurrency-audit` |
| Anesthesia ASA base units + start/stop timestamps + P-mod to allowed cents | `med-anesthesia-time-unit-math` |
| Inpatient claim DX + POA flags vs CMS HAC list to DRG exclusion audit | `med-aprdrg-hac-poa-exclusion` |
| Open patient & insurance AR ledger CSV to 0-30/31-60/61-90/91-120/120+ tie | `med-ar-aging-bucket-reconcile` |
| ASC device-intensive procedure FB/FC modifier credit reduction math | `med-asc-device-intensive-offset` |
| ASC multi-procedure claim lines to 100%/50% surgical & device-intensive math | `med-asc-multiple-proc-discount` |
| Auto-PIP claim batch vs remaining policy MEDPAY/PIP limit exhaustion math | `med-auto-pip-policy-exhaust-tracker` |
| Behavioral health IOP/PHP daily attendance hours vs Rev 0905/0906/0912 tie | `med-bh-iop-php-perdiem-check` |
| Behavioral health 90832/90834/90837/90846/90847 session-minute audit | `med-bh-timed-cpt-duration-check` |
| Clinical engineering biomedical device inventory to PM/calibration schedule | `med-biomed-pm-calibration-overdue` |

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
