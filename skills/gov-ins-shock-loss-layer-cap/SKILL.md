---
name: gov-ins-shock-loss-layer-cap
description: Route unstructured operational memos to 1 of 16 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Historical individual claims CSV to primary ($100k) vs excess-layer loss split | `gov-ins-shock-loss-layer-cap` |
| Casualty loss payments CSV + per-claim & aggregate SIR caps to carrier excess due | `gov-ins-sir-aggregate-erosion` |
| Claim metadata + policy history JSON to deterministic SIU referral red-flag log | `gov-ins-siu-redflag-rule-score` |
| State SR-22 / FR-44 / BMC-91X financial-responsibility filings log to deadline QA | `gov-ins-sr22-bmc91x-filing-sla` |
| Self-funded health claims CSV + specific/aggregate attachment to stop-loss recovery | `gov-ins-stoploss-spec-agg-audit` |
| Non-admitted surplus-lines binder + state tax table to tax, stamping fee & total | `gov-ins-surplus-lines-tax-stamp` |
| Auto total-loss CCC valuation + state tax/title + salvage bid to net claim cost | `gov-ins-totalloss-salvage-tax` |
| Gross policy premiums & claims CSV + QS/XoL treaty terms to net ceded/retained | `gov-ins-treaty-qs-xol-cession` |
| Claim transaction history CSV to accident-year x 12/24/36m loss triangle matrix | `gov-ins-triangle-ay-dev-build` |
| Insurance agency premium-trust bank ledger vs carrier payables to fiduciary tie | `gov-ins-trust-account-sweep-tie` |
| Policy written-premium register + valuation date to earned vs unearned (UEPR) CSV | `gov-ins-uepr-daily-prorata-tie` |
| Multi-vehicle UM/UIM policy + at-fault BI payout to stacked & offset UIM cap | `gov-ins-um-uim-stacking-offset` |
| Umbrella/Excess policy schedule vs underlying GL/AL/EL limits to coverage-gap | `gov-ins-umbrella-underlying-gap` |
| Workplace injury report text to FROI body-part/nature codes & OSHA 300 flag | `gov-ins-wc-froi-osha-intake` |
| Estimated WC payroll vs actual year-end payroll CSV to premium audit true-up | `gov-ins-wc-payroll-audit-trueup` |
| Payroll-by-NCCI-class CSV to exact manual premium & EMR-adjusted total | `workers-comp-emr-audit` |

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
