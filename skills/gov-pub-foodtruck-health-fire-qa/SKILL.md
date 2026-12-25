---
name: gov-pub-foodtruck-health-fire-qa
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Start your reply with `{` and end with `}`. Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Mobile food-vendor permit packet to commissary, health-score & UL-300 gate | `gov-pub-foodtruck-health-fire-qa` |
| Municipal fixed-asset & infrastructure CSV to GASB 34 depreciation & tag tie | `gov-pub-gasb34-asset-deprec-tie` |
| Government employee travel voucher + GSA CONUS table to compliant reimbursement | `gov-pub-gov-travel-gsa-voucher` |
| Grading permit earthwork cut/fill cubic yards + truck cap to haul-route bond | `gov-pub-grading-cutfill-haul-qa` |
| Floor-plan room areas & IBC occupancy uses to max posted occupant-load table | `gov-pub-ibc-occupancy-load-calc` |
| City IT/HR/Finance central-service cost pool + metrics to ICAP department split | `gov-pub-icap-central-chargeback` |
| Ballot-initiative random-sample verification CSV to projected valid % & margin | `gov-pub-initiative-sample-verify` |
| Detention commissary orders, deposits & court-garnishments to inmate trust tie | `gov-pub-inmate-commissary-trust` |
| Proposed site land-use sqft/units + ITE trip rates to AM/PM peak trip table | `gov-pub-ite-traffic-trip-gen` |
| Jury-service attendance & round-trip miles CSV to juror per-diem & mileage pay | `gov-pub-jury-pool-stipend-tieout` |
| Title commitment Schedule B-I & B-II text to requirement & exception checklist JSON | `gov-re-title-commitment-sched-b` |
| Purchase price, loan amount & rate card to owner/lender simultaneous title fee | `gov-re-title-simultaneous-issue` |
| Deed consideration, mortgage amount & county fee table to transfer/recording fees | `gov-re-transfer-tax-recording` |
| Loan Estimate vs Closing Disclosure fee lines to TRID 0%/10% tolerance cure audit | `gov-re-trid-le-cd-tolerance` |
| Property management trust bank statement, book GL & tenant deposit ledger 3-way tie | `gov-re-trust-3way-reconcile` |
| Affiliate proposed Rule 144 share sale + 4-week volume CSV to 1%/ADTV cap | `leg-sec-form-144-volume-cap` |
| Venture round closing investors CSV by state to Form D annual & Blue Sky | `leg-sec-form-d-blue-sky-amend` |
| Supplier Conflict Minerals CMRT CSVs to SEC Form SD 3TG smelter parity | `leg-sec-form-sd-cmrt-rollup` |
| SEC Regulation A Form 1-A/1-K offering CSV to Tier 1 $20M / Tier 2 $75M | `leg-sec-reg-a-tier-cap-audit` |
| Grant general-ledger cash & obligation CSV to Form SF-425 line tie-out | `leg-sf425-federal-cash-tieout` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings (including `""`, `"   "`, `" hi "`, `"true"`, `"false"`, `"null"`, `"07"`, `"a,1;b,2"`, long hex/repeated strings, colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes and exact character count.
     - NEVER unquote `"true"` to `true`, `"false"` to `false`, `"null"` to `null`, or `"07"` to `7`.
     - NEVER split a quoted `;` or `|` string (`"a,1;b,2"`) into a JSON array.
     - NEVER add a second pair of escaped quotes (double-quoting), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER shorten long repeated/hex strings.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Quoted & Delimited Check
Please review and process the following request details:
- pad_line: " hi "
- flag_str: "true"
- code: "07"
- rows_str: "a,1;b,2"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","flag_str":"true","code":"07","rows_str":"a,1;b,2","raw_title":"Broken {brace"}}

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
