---
name: med-cms-hcc-risk-score-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Patient demographics + ICD-10-CM list to CMS-HCC v28 RAF score arithmetic | `med-cms-hcc-risk-score-calc` |
| CMS-9115 Patient Access / Provider Directory FHIR API SLA uptime rollup | `med-cms-interoperability-api-uptime` |
| CPT Work/PE/MP RVUs + MAC locality GPCI + CF to Medicare allowed cents | `med-cms-mpfs-rvu-gpci-calc` |
| CMS-1500 Box 19 supplemental PWK/CLIA/NDC/narrative token parser | `med-cms1500-box19-supplemental-parse` |
| CMS-1500 Box 25-30 TIN/EIN, assignment, paid & balance-due cent proof | `med-cms1500-box25-30-balance-tie` |
| Unlisted CPT/HCPCS (xx999 / NOC) claims to narrative & PWK attachment check | `med-cpt-unlisted-xx999-pwk-check` |
| Hospital crash-cart tamper-seal serials & earliest-expiring item log | `med-crash-cart-seal-expiry-log-audit` |
| Critical care discrete timestamp segments minus bundled procedures to units | `med-critical-care-99291-time-calc` |
| Critical-value lab callback audit log (verified TS -> read-back TS <= 30m) | `med-critical-lab-callback-30m-sla` |
| DEA Form 222 / CSOS electronic CII order lines vs wholesaler invoice check | `med-dea-form222-csos-receipt-tie` |
| Provider Tax ID (EIN XX-XXXXXXX vs SSN) vs X12 837 REF*EI/SY qualifier check | `med-tin-ein-ssn-837-qualifier-audit` |
| TRICARE Prime/Select sponsor-rank copay & catastrophic cap accumulator | `med-tricare-champus-drg-cat-cap` |
| UB-04 FL 31-36 occurrence codes & occurrence span date-range check | `med-ub04-fl31-36-occurrence-spans` |
| UB-04 FL 39-41 value codes, covered/non-covered days & dollar math | `med-ub04-fl39-41-value-codes-tie` |
| UB-04 FL 66-72 ICD-10-CM POA indicators (Y/N/U/W/1) & PCS dates check | `med-ub04-fl66-72-poa-icd-align` |
| VA Community Care Network (CCN) 837 claim referral-number & SEOC audit | `med-va-community-care-edi-check` |
| CDC VFC continuous digital data-logger (DDL) CSV to temp excursion audit | `med-vaccine-cold-chain-ddl-excursion` |
| Optometry V-code frame/lens/contact claim vs plan allowance & copay math | `med-vision-vcode-allowance-calc` |
| State workers-comp percent-of-Medicare & billed-cap fee calculator | `med-workers-comp-fee-sched-calc` |
| Patient demographics + DOS + STC list to valid X12 270 inquiry payload | `med-x12-270-inquiry-build` |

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
