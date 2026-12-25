---
name: mfg-drip-tape-lateral-eu-check
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Start your reply with `{` and end with `}`. Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Annual all-employee W-2/SCT total comp CSV to SEC CEO Pay Ratio calc | `hr-comp-exec-pay-ratio-sec` |
| Proxy executive peer-group comp table CSV to P25/P50/P75 benchmark JSON | `hr-comp-proxy-peer-percentile` |
| Vendor/internal SPIFF cash & trip rewards CSV to W-2 vs 1099-NEC audit | `hr-comp-spiif-sales-contest-tax` |
| Staffing-agency temporary worker injury logs to host vs agency OSHA 300 | `hr-compliance-osha-temp-worker` |
| Ethics/hotline case intake log CSV to acknowledgment & triage SLA audit | `hr-compliance-whistleblower-sla` |
| Drip-tape emitter GPH, spacing, row length & slope to lateral pressure & EU% | `mfg-drip-tape-lateral-eu-check` |
| Bale inventory weights, forage quality & herd headcount to winter hay runway | `mfg-drought-hay-days-destock-calc` |
| Public water system Tier 1-3 tap Pb/Cu samples CSV to 90th-percentile AL QA | `mfg-epa-lcr-lead-90th-pct-calc` |
| HVAC/chiller >=50-lb refrigerant service logs to EPA Sec 608 annualized leak% | `mfg-epa608-refrigerant-leak-rate` |
| Annual chemical purchase/inventory CSV to EPCRA 312 Tier II & 313 TRI triggers | `mfg-epcra-tier2-tri-threshold` |
| Equine boarding stable horse weights, grain/hay specs & vet dates to feed/ics | `mfg-equine-barn-ration-deworm-ics` |
| Daily weather CSV (T, RH, u2, Rs) + crop Kc stages to FAO-56 ETo & ETc | `mfg-fao56-eto-kc-water-balance` |
| Tailwater pond stage-area-volume table, inflow, pan evap & pumpout to balance | `mfg-farm-pond-seepage-stage-bal` |
| Cattle lot in-weights, feed delivered & closeout weights to ADG, FCR & $/cwt | `mfg-feedlot-adg-fcr-breakeven` |
| Environmental Chain-of-Custody forms + cooler receipt temp CSV to lab log QA | `mfg-field-coc-preserv-hold-qa` |
| Chained CTE query refactored to single-pass derived subqueries | `std-sql-cte-to-subquery-inline` |
| DDL + PII column policy to analyst-safe masked CREATE VIEW SQL | `std-sql-data-masking-view-gen` |
| Duplicate CDC feed to latest-per-key SQL via QUALIFY / ROW_NUMBER | `std-sql-dedup-latest-tiebreak` |
| Multi-grain unique user SQL avoiding additive COUNT(DISTINCT) error | `std-sql-distinct-count-exact-rollups` |
| CSV/JSONL archive spec to DuckDB partitioned ZSTD Parquet COPY SQL | `std-sql-duckdb-parquet-glob-copy` |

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
