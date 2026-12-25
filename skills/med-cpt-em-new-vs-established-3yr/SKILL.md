---
name: med-cpt-em-new-vs-established-3yr
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Office E/M 99202-99205 vs 99211-99215 3-year same-specialty TIN check | `med-cpt-em-new-vs-established-3yr` |
| Time-based 2021/2023 AMA E/M outpatient/inpatient CPT vs logged minutes | `med-cpt-em-time-threshold-check` |
| Medicare G2211 visit complexity add-on vs modifier 25 & 99202-99215 check | `med-cpt-g2211-visit-complexity-audit` |
| Annual AMA CPT & CMS HCPCS Level II quarterly release delta classifier | `med-cpt-hcpcs-annual-code-diff` |
| Molecular pathology Tier-1 (81161-81383) vs Tier-2 (81400-81408) & Z-code | `med-cpt-lab-mo-pathology-81xxx-tier` |
| Same-day E/M + surgical procedure CPT claims to mod 25 (0/10d) vs 57 (90d) | `med-cpt-mod25-57-global-em-audit` |
| Bilateral modifier 50 vs anatomical LT/RT conflict & unit=1 audit | `med-cpt-mod50-vs-ltrt-mutex-lint` |
| Post-op surgical CPTs inside 10/90d global window to 58/78/79 modifier check | `med-cpt-mod58-78-79-postop-audit` |
| Generic modifier 59 lines + encounter metadata to XE/XS/XP/XU selector | `med-cpt-mod59-to-xepsu-upgrade` |
| Repeat procedure modifier 76 vs 77 rendering-NPI parity & timestamp audit | `med-cpt-mod76-77-repeat-npi-audit` |
| Same-day repeat test modifier 91 (8xxxx lab) vs 76/77 (imaging/cardiology) | `med-cpt-modifier-91-vs-76-lab-vs-diag` |
| Telehealth modifiers 95/GT/GQ/G0/FS/FR site-and-asynchronous validator | `med-cpt-modifier-95-gt-gq-fs-audit` |
| Telehealth CPT modifier 93/95/GT/FQ pairing against POS 02/10 rules | `med-cpt-modifier-gq-gt-93-tele-pair` |
| 4-slot claim line CPT modifiers to pricing-first canonical order sorter | `med-cpt-modifier-pricing-seq-sort` |
| CMS CLIA-waived test list vs CPT modifier QW enforcement & date window | `med-cpt-modifier-qw-clia-waived` |
| HIPAA Breach Notification (45 CFR 164.404-408) 60-day & >=500 threshold | `med-hipaa-breach-60day-clock-calc` |
| HIPAA Accounting of Disclosures (45 CFR 164.528) 6-year log & TPO filter | `med-hipaa-disclosure-accounting-6yr` |
| Clinic outbound medical-records fax log vs recipient verification audit | `med-hipaa-fax-misdirected-log-triage` |
| Retired medical-device/server asset disposal log vs NIST 800-88 wipe log | `med-hipaa-media-destruction-cert-tie` |
| Patient ROI / HIPAA Right-of-Access (45 CFR 164.524) 30-day & fee cap | `med-hipaa-right-of-access-30d-sla` |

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
