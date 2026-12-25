---
name: hr-biz-parallel-payroll-cutover
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Legacy payroll register vs new HRIS parallel test CSV to penny diff QA | `hr-biz-parallel-payroll-cutover` |
| Payroll check register vs IT SSO logins & badge swipes to ghost check | `hr-biz-payroll-audit-phantom-ee` |
| NACHA ACH direct-deposit batch file vs approved payroll register to hash | `hr-biz-payroll-bank-nacha-audit` |
| Payroll provider tax-impound bank debits vs 941/state filings to tie | `hr-biz-payroll-tax-escrow-recon` |
| PEO admin PEPM + bundled SUI/WC rates vs standalone quotes to TCO diff | `hr-biz-peo-vs-inhouse-cost-model` |
| Optional annual PTO buyback election window JSON to IRS constructive-rec | `hr-pto-cashout-constructive-rec` |
| App-based courier/driver trip logs to Seattle PSST day-worked accrual | `hr-pto-seattle-gig-app-sick` |
| Hearing conservation audiogram CSV to OSHA 1910.95 STS 10dB shift QA | `hr-safety-audiometric-sts-log` |
| Warehouse/plant operator roster to OSHA 1910.178 3-year PIT eval log | `hr-safety-forklift-3yr-eval` |
| Authorized maintenance tech roster to OSHA 1910.147 annual LOTO audit | `hr-safety-loto-annual-inspect` |
| Union craft dispatch list + job req to apprentice/journeyman ratio check | `hr-screen-union-apprentice-tier` |
| Public-company specified-employee separations to IRC §409A 6-mo delay | `hr-sep-deferred-comp-409a-6mo` |
| Terminated staff IT asset ledger + FedEx return tracking to recovery QA | `hr-sep-laptop-asset-return-log` |
| Termination timestamps CSV + IAM/SSO/VPN deprovision logs to SLA audit | `hr-sep-offboard-access-revoke` |
| Proposed RIF roster + severance/COBRA costs to monthly payback-period | `hr-sep-rif-budget-payback-model` |
| Company-car mileage logs + vehicle FMV to IRS Annual Lease Value W-2 | `hr-tax-imputed-auto-alvc-lease` |
| NYC/suburban quarterly payroll totals to NY MCTMT Zone 1/2 tax tiers | `hr-tax-ny-mctmt-zone-tier` |
| Multi-department payroll register CSV to balanced ERP GL journal entry | `hr-tax-payroll-gl-costcenter` |
| S-Corp >2% shareholder health/HSA benefits CSV to W-2 Box 1/14/12 | `hr-tax-s-corp-2pct-health-w2` |
| Multi-state mid-year transfer employee YTD wages to SUI credit rules | `hr-tax-sui-wage-base-transfer` |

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
