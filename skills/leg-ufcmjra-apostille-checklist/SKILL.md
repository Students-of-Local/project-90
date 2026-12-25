---
name: leg-ufcmjra-apostille-checklist
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Start your reply with `{` and end with `}`. Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Foreign court judgment enforcement packet to Hague Apostille & UFCMJRA | `leg-ufcmjra-apostille-checklist` |
| Intent-to-Use 1(b) trademark NOA dates + extension log to 36m max .ics | `leg-uspto-sou-extension-cap` |
| WIPO ST.26 biosequence listing XML header vs patent spec to parity lint | `leg-uspto-st26-xml-header-qa` |
| Third-party TM application watch + prior-use dossier to 30d post-pub | `leg-uspto-tm-letter-protest` |
| Webpage trademark specimen metadata JSON to TMEP 904.03(i) validity QA | `leg-uspto-tmep904-specimen-qa` |
| TTAB Opposition/Cancellation institution date to Rule 2.120 trial .ics | `leg-uspto-ttab-trial-schedule` |
| VA rating decision percentages + decision dates to combined math & 1yr | `leg-va-ama-appeal-rating-calc` |
| SEC XBRL instance + _cal.xml linkbase to parent-child arithmetic check | `leg-xbrl-calc-linkbase-verify` |
| Write reports or case summaries to document investigations | `onet-13095-write-reports-case-summaries-document` |
| Record information, such as prisoner identification, charges, and incidents of inmate disturbance | `onet-15255-record-prisoner-identification-charges-incidents` |
| Design, use, or maintain databases and software applications | `onet-17544-design-use-maintain-databases-software` |
| Evaluate records of communications | `onet-17546-evaluate-records-communications-telephone-calls` |
| Validate known intelligence with data from other sources | `onet-17555-validate-known-intelligence-data-sources` |
| Study communication code languages or foreign languages to translate intelligence | `onet-17559-study-communication-code-languages-foreign` |
| Implement or monitor processes to reduce property or financial losses | `onet-17560-implement-monitor-reduce-property-financial` |
| Conduct store audits to identify problem areas or procedural deficiencies | `onet-17563-conduct-store-audits-identify-problem` |
| Maintain documentation or reports on security-related incidents or investigations | `onet-17567-maintain-documentation-reports-security-incidents` |
| Monitor compliance with standard operating procedures for loss prevention, physical security, or risk management | `onet-17568-monitor-compliance-standard-operating-loss` |
| Prepare written reports on investigations | `onet-17570-prepare-written-reports-investigations` |
| Conduct employee background investigations and review reports with operational or human resources managers | `onet-17576-conduct-employee-background-investigations-review` |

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
