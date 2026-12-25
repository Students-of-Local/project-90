---
name: leg-prompt-payment-interest
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Agency vendor invoice receipt/acceptance dates to Prompt Payment interest | `leg-prompt-payment-interest` |
| PTAB Inter Partes Review petition draft + service date to 1yr & 14k check | `leg-ptab-ipr-wordcount-bar-qa` |
| Transit procurement contract text to FTA Buy America & Title VI checklist | `leg-public-transit-fta-clause` |
| Public construction contract + bid/perf/payment bonds to face-value audit | `leg-public-works-bond-verify` |
| Electric/telecom outage ticket CSV to PUC SAIDI/SAIFI & notice SLA JSON | `leg-puc-utility-outage-sla` |
| C-Corp stock issuance, balance sheet & redemption CSV to IRC 1202 QSBS | `leg-qsbs-1202-eligibility-qa` |
| Proposed district census-block assignment CSV to ideal-pop % deviation | `leg-redistricting-pop-deviation` |
| Registered agent Service of Process intake log CSV to 24h forwarding SLA | `leg-reg-agent-sop-sla-audit` |
| Daily share-repurchase execution CSV + 4-wk ADTV to Rule 10b-18 safe QA | `leg-rule-10b18-buyback-cap` |
| Agency NPRM public comment JSONL to form-letter cluster & unique count | `leg-rulemaking-comment-cluster` |
| Bidder officer/entity list vs SAM Exclusions CSV to clearance log JSON | `leg-sam-exclusions-fuzzy-clear` |
| Vendor bid packet + SAM.gov JSON export to UEI, CAGE & active-date audit | `leg-sam-uei-cage-attest-check` |
| Service Contract Act hours CSV + WD health-welfare rate to fringe tie-out | `leg-sca-health-welfare-calc` |
| Employee global equity plan grant counts by country to local filing gate | `leg-sebi-eu-prospectus-exempt` |
| SEC Form 10-K Exhibits 21, 23, 31 & 32 packet to subsidiary & SOX audit | `leg-sec-10k-exhibits-21-31-32` |
| SEC XBRL HTML/XML numeric table tags to scale-factor & unit consistency | `leg-sec-10k-xbrl-unit-scale-qa` |
| Daily NMS equity/option trading blotter CSV to SEC Rule 13h-1 Form 13H | `leg-sec-13h-large-trader-check` |
| Insider Form 4 buy/sell trades CSV to Section 16(b) 6-month short-swing | `leg-sec-16-section16b-swing` |
| Public company D&O questionnaire CSV to Nasdaq 5605 / NYSE 303A audit | `leg-sec-202a-director-indep` |
| Money-market fund holdings CSV to SEC Rule 2a-7 25% daily / 50% weekly | `leg-sec-2a7-mmf-liquidity-calc` |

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
