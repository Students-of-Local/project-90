---
name: med-hospice-noe-5day-timely-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Hospice election start date vs Notice of Election (NOE) 5-day penalty calc | `med-hospice-noe-5day-timely-calc` |
| Hospice Routine Home Care days 1-60 vs 61+ & last-7-day SIA billing math | `med-hospice-tiered-rhc-sia-calc` |
| Hospital unit ADT midnight census reconciliation (admit/transfer/discharge) | `med-hospital-bed-board-census-tie` |
| Approved 501(r) charity application retroactive 240-day account refund calc | `med-hospital-charity-100pct-retro` |
| 12-month Medicare/commercial allowed claims CSV to IRS 501(r) AGB % calc | `med-hospital-charity-agb-lookback` |
| CMS Medicare DSH SSI-ratio + Medicaid-fraction DPP % calculation audit | `med-hospital-dsh-ucp-ssi-factor` |
| Hospital price-transparency CMS 2.0 machine-readable JSON/CSV schema audit | `med-hospital-mrf-45cfr180-lint` |
| Physician/specialist ED on-call calendar shifts vs contract stipend payout | `med-hospital-oncall-stipend-payroll` |
| HIM inpatient/outpatient coding queue timestamps to charts/hr & CMI math | `med-icd10-coder-productivity-rollup` |
| ACA Marketplace HHS-HCC risk-adjustment edge-server ICD-10 mapping check | `med-icd10-risk-adj-elixhauser-hhs` |
| Injury/fracture ICD-10-CM 7th-char (A/D/S/B-R) vs encounter type audit | `med-icd10cm-7th-char-encounter-ext` |
| ICD-10-CM E08-E13 diabetes combination code & Z79.4 insulin pairing | `med-icd10cm-diabetes-combo-audit` |
| Claim ICD-10-CM diagnosis array vs CMS Excludes1 mutual-exclusion check | `med-icd10cm-excludes1-pair-audit` |
| ICD-10-CM 'Code first / Use additional code' sequencing order validator | `med-icd10cm-excludes2-seq-order` |
| Injury/trauma claims V00-Y99 external cause, activity & status sequencing | `med-icd10cm-external-cause-seq` |
| ICD-10-CM encounter diagnosis batch vs Oct-1 fiscal-year validity check | `med-icd10cm-fy-effective-window` |
| Claim diagnosis list bilateral code vs separate left+right code conflict | `med-icd10cm-laterality-bilateral-dup` |
| ICD-10-CM laterality code position vs explicit Left/Right/Bilateral tag | `med-icd10cm-laterality-digit-check` |
| ICD-10-CM diagnosis codes vs patient age & sex CMS MCE edit validator | `med-icd10cm-mce-age-sex-conflict` |
| Oncology registry ICD-10-CM C/D0-D4 codes vs morphology behavior table | `med-icd10cm-neoplasm-behavior-table` |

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
