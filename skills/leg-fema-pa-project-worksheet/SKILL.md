---
name: leg-fema-pa-project-worksheet
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Disaster recovery force-account labor & equipment CSV to FEMA PA 75/25 | `leg-fema-pa-project-worksheet` |
| FERC electric/gas tariff filing notice log to 21d intervention & 60d .ics | `leg-ferc-tariff-intervention` |
| University student export CSV + FERPA opt-out flags to disclosure audit | `leg-ferpa-directory-optout-chk` |
| Entity cap table + officer roster JSON to FinCEN BOI >=25% & control | `leg-fincen-boi-control-audit` |
| Crypto module config JSON + CMVP cert CSV to active FIPS 140-2/3 audit | `leg-fips-140-cmvp-cert-audit` |
| FOIA release packet text + Exemption 6/7(C) rules to residual PII scan | `leg-foia-exemption6-pii-redact` |
| FOIA search/review/duplication hours + requester tier to fee-estimate | `leg-foia-fee-waiver-cost-calc` |
| FOIA inter-agency consultation & referral log CSV to SLA tracking JSON | `leg-foia-multiagency-referral` |
| FOIA withheld-document metadata CSV to Vaughn Index & Exemption audit | `leg-foia-vaughn-index-audit` |
| Payroll/sales state nexus CSV vs Secretary of State registrations audit | `leg-foreign-qual-nexus-audit` |
| Food supply-chain lot shipments CSV to FDA FSMA 204 KDE & TLC parity | `leg-fsma-204-kde-tlc-audit` |
| ADA paratransit trip pickup/dropoff CSV to FTA on-time & zero-denial JSON | `leg-fta-paratransit-otp-audit` |
| Influencer/affiliate post copy & metadata JSON to FTC #ad clarity audit | `leg-ftc-endorsement-disclosure` |
| Gaming patron sign-up/promo CSV vs state Self-Exclusion list to block JSON | `leg-gaming-self-exclude-audit` |
| Entity closing checklist + Certificates of Good Standing CSV to 30d age | `leg-good-standing-cert-fresh` |
| Completed federal contract packet to FAR 4.804 closeout readiness JSON | `leg-gov-closeout-release-audit` |
| Public agency vendor contract to state open-records & confidentiality check | `leg-gov-foia-carveout-clause` |
| Technical data deliverable packet to DFARS 252.227-7013 legend audit JSON | `leg-gov-ip-data-rights-legend` |
| Federal GSA building lease text + CPI tax bill to operating-cost escalation | `leg-gov-lease-gsa-escalation` |
| Multi-year government contract option schedule to FAR 17.207 notice .ics | `leg-gov-option-year-exercise` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings in the memo (including `""`, `"   "`, `" hi "`, `"07"`, long colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes (`" hi "`, `"07"`). NEVER add a second pair of escaped quotes (`"\" hi \""`), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER unquote `"07"` to `7`.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Blank & Quote Check
Please review and process the following request details:
- pad_line: " hi "
- empty_line: ""
- code: "07"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","empty_line":"","code":"07","raw_title":"Broken {brace"}}

Input:
Ticket: Sample Array & Escape Import
Incoming operational details below:
- rows_csv: "k,v\n1,a\n2,b"
- tsv_list: ["A\tB"]
- items: [{"a":1,"b":"x","c":true}]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"rows_csv":"k,v\n1,a\n2,b","tsv_list":["A\tB"],"items":[{"a":1,"b":"x","c":true}]}}

Input:
Memo - Sample Typed Field Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x","y"]
- num_text: 42
- dec_text: 3.14
- btch_sz: 8

Output:
{"workflow":"<exact-column-2-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14,"btch_sz":8}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
