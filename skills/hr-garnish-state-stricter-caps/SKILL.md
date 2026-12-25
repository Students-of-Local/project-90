---
name: hr-garnish-state-stricter-caps
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Multi-state creditor garnishments CSV to NY/CA/PA/TX stricter cap audit | `hr-garnish-state-stricter-caps` |
| Federal Education AWG notice + disposable earnings to 15% cap math | `hr-garnish-student-loan-awg` |
| Australian OTE payroll register CSV to 11.5%/12% Superannuation SG math | `hr-global-au-super-guarantee-qa` |
| Canadian terminated/LOA employee payroll to Service Canada ROE Blocks 15-17 | `hr-global-ca-roe-insurable-hrs` |
| Canadian provincial employee 4-week wages CSV to statutory holiday pay | `hr-global-ca-stat-holiday-pay` |
| German payroll sick-6wk (Entgeltfortzahlung) & parental leave tracker | `hr-global-de-kurzarbeit-eltern` |
| EU Blue Card sponsorship offers CSV to national 1.0x/1.5x salary floor | `hr-global-eu-blue-card-salary` |
| Employee/candidate GDPR Art 15 SAR export to third-party PII redaction | `hr-global-eu-gdpr-dsar-hr-redact` |
| French employee 35h/Forfait-Jours logs to CP 2.08/2.5 & RTT day ledger | `hr-global-fr-rtt-cp-leave-bank` |
| Rejected EU/UK ATS applicants CSV to 6-to-24-month GDPR deletion queue | `hr-global-gdpr-candidate-purge` |
| Age-65+ employees applying for Medicare Part A to 6-mo HSA clawback risk | `hr-hsa-medicare-6mo-lookback` |
| HDHP enrollment months + HSA EE/ER contributions + age to IRC §223 cap | `hr-hsa-pro-rata-last-month-qa` |
| Form I-9 presented document entries to List A vs List B+C validity audit | `hr-i9-doc-list-combination-qa` |
| Expired EAD + timely I-797C receipt notice to 540-day auto-extension date | `hr-i9-ead-540d-auto-extend` |
| Remote E-Verify I-9 inspection logs to DHS alternative-procedure audit | `hr-i9-remote-alt-proc-qa` |
| Job req library CSV to degree-requirement vs skill-tier inflation audit | `hr-jd-degree-inflation-check` |
| ATS EEO/VEVRAA/503 self-ID form JSON to OMB-approved wording & opt-out QA | `hr-jd-eeo-self-id-voluntary` |
| EU job posting draft to EU Pay Transparency Directive pre-interview lint | `hr-jd-eu-pay-directive-lint` |
| Job posting bullet list to contradictory years-experience & title check | `hr-jd-exp-years-contradiction` |
| Application form & job posting to Ban-the-Box criminal-history lint | `hr-jd-fair-chance-ban-box` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields -- if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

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

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
